import io
from unittest.mock import patch

def test_homepage(client): assert client.get('/').status_code == 200
def test_health(client): assert client.get('/api/health').json['status'] == 'ok'
def test_empty_question(client):
    response=client.post('/api/chat',json={'question':' '})
    assert response.status_code == 400

def test_chat_without_indexed_context(client):
    response=client.post('/api/chat',json={'question':'What is this about?'})
    assert response.status_code == 200
    assert response.json['sources'] == []

def test_upload_invalid_extension(client):
    response=client.post('/api/documents/upload',data={'file':(io.BytesIO(b'abc'),'note.txt')},content_type='multipart/form-data')
    assert response.status_code == 400

def test_upload_pdf_indexing(client, app):
    fake_pages=[{'page_number':1,'text':'The project deadline is Friday.'}]
    with patch.object(app.extensions['pdf_service'],'extract_pages',return_value=fake_pages):
        response=client.post('/api/documents/upload',data={'file':(io.BytesIO(b'%PDF-1.4 fake'),'sample.pdf')},content_type='multipart/form-data')
    assert response.status_code == 201
    assert response.json['document']['filename'] == 'sample.pdf'
    assert client.get('/api/documents/').json['documents']

def test_document_delete(client, app):
    registry=app.extensions['document_registry']
    registry.add({'document_id':'abc','filename':'a.pdf','page_count':1,'chunk_count':1})
    response=client.delete('/api/documents/abc')
    assert response.status_code == 200
    assert not registry.contains('abc')

def test_missing_document(client): assert client.get('/api/documents/missing').status_code == 404
