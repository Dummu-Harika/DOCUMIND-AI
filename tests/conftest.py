import pytest
from app import create_app
from app.services.document_registry import DocumentRegistry

class FakeEmbedding:
    def embed_documents(self, texts): return [[0.1, 0.2] for _ in texts]
    def embed_query(self, text): return [0.1, 0.2]
class FakeVector:
    def __init__(self): self.rows=[]
    def add_chunks(self, chunks, embeddings): self.rows.extend(chunks)
    def query(self, embedding, top_k=5, document_id=None):
        rows=[r for r in self.rows if not document_id or r['document_id']==document_id][:top_k]
        return [{"chunk_text":r['chunk_text'],"metadata":{k:r[k] for k in ('document_id','filename','page_number')},"distance":0.1} for r in rows]
    def delete_document(self, document_id): self.rows=[r for r in self.rows if r['document_id']!=document_id]
    def count(self): return len(self.rows)
class FakeLLM:
    def generate(self, question, context): return f"Grounded answer for: {question}"

@pytest.fixture
def app(tmp_path):
    registry=DocumentRegistry(str(tmp_path/'docs.json'))
    app=create_app({"TESTING":True,"UPLOAD_FOLDER":str(tmp_path/'uploads'),"CHROMA_PATH":str(tmp_path/'chroma'),"DOCUMENT_REGISTRY":registry,"EMBEDDING_SERVICE":FakeEmbedding(),"VECTOR_SERVICE":FakeVector(),"LLM_SERVICE":FakeLLM(),"GROQ_API_KEY":"test-key"})
    return app

@pytest.fixture
def client(app): return app.test_client()
