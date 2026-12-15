
import pytest

fitz = pytest.importorskip("fitz")

from app.services.pdf_service import PDFService, PDFProcessingError


def test_extract_pdf_pages(tmp_path):
    path = tmp_path / "sample.pdf"

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello PDF world")
    doc.save(path)
    doc.close()

    pages = PDFService().extract_pages(str(path))

    assert pages[0]["page_number"] == 1
    assert "Hello PDF" in pages[0]["text"]


def test_invalid_pdf_rejected(tmp_path):
    path = tmp_path / "bad.pdf"
    path.write_text("not a pdf")

    with pytest.raises(PDFProcessingError):
        PDFService().extract_pages(str(path))


def test_empty_pdf_rejected(tmp_path):
    path = tmp_path / "empty.pdf"

    # Create a valid PDF with one blank page.
    doc = fitz.open()
    doc.new_page()
    doc.save(path)
    doc.close()

    # Empty PDF text extraction should raise PDFProcessingError.
    with pytest.raises(PDFProcessingError):
        PDFService().extract_pages(str(path))


def test_chunk_page_metadata():
    chunks = PDFService().chunk_pages(
        [{"page_number": 3, "text": "A" * 50}],
        "doc1",
        "x.pdf",
        20,
        5
    )

    assert chunks
    assert chunks[0]["document_id"] == "doc1"
    assert chunks[0]["page_number"] == 3
