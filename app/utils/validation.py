import uuid
from pathlib import Path

def make_document_id(): return uuid.uuid4().hex

def validate_pdf_upload(file_storage, max_bytes):
    name=file_storage.filename or ""
    if not name.lower().endswith(".pdf"): return False, "Unsupported file type. Upload a .pdf file."
    data=file_storage.stream.read(max_bytes + 1)
    file_storage.stream.seek(0)
    if not data: return False, "The uploaded file is empty."
    if len(data) > max_bytes: return False, "File exceeds the 20 MB upload limit."
    if not data.startswith(b"%PDF-"): return False, "The file signature is not a valid PDF."
    content_type=(file_storage.mimetype or "").lower()
    if content_type not in ("application/pdf", "application/octet-stream"):
        return False, "Invalid MIME type. Upload a PDF document."
    return True, "Valid PDF upload."
