import io
from werkzeug.datastructures import FileStorage
from app.utils.validation import validate_pdf_upload

def fs(name, data, mime='application/pdf'):
    return FileStorage(stream=io.BytesIO(data), filename=name, content_type=mime)

def test_valid_pdf_signature(): assert validate_pdf_upload(fs('x.pdf', b'%PDF-1.4 content'), 100)[0]
def test_invalid_extension(): assert not validate_pdf_upload(fs('x.txt', b'%PDF-'), 100)[0]
def test_empty_upload(): assert 'empty' in validate_pdf_upload(fs('x.pdf', b''), 100)[1]
def test_bad_signature(): assert 'signature' in validate_pdf_upload(fs('x.pdf', b'not pdf'), 100)[1]
def test_size_limit(): assert '20 MB' in validate_pdf_upload(fs('x.pdf', b'%PDF-'+b'x'*100), 20)[1]
