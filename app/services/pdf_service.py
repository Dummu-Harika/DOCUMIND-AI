
import fitz
from .chunking_service import chunk_text


class PDFProcessingError(Exception):
    """Raised when a PDF cannot be safely processed."""


class PDFService:

    def extract_pages(self, path: str) -> list[dict]:
        doc = None

        try:
            doc = fitz.open(path)

            if doc.is_encrypted:
                if not doc.authenticate(""):
                    raise PDFProcessingError(
                        "Encrypted PDFs are not supported. Upload an unlocked PDF."
                    )

            if len(doc) == 0:
                raise PDFProcessingError("The PDF contains no pages.")

            pages = [
                {
                    "page_number": i + 1,
                    "text": page.get_text("text").strip()
                }
                for i, page in enumerate(doc)
            ]

            # Check whether the PDF contains extractable text.
            if not any(page["text"] for page in pages):
                raise PDFProcessingError(
                    "No extractable text found in this PDF. "
                    "It may be blank or scanned. OCR is required for scanned PDFs."
                )

            return pages

        except PDFProcessingError:
            raise

        except Exception as exc:
            raise PDFProcessingError(
                "The uploaded file is not a valid readable PDF."
            ) from exc

        finally:
            if doc is not None:
                doc.close()

    def chunk_pages(
        self,
        pages,
        document_id,
        filename,
        chunk_size=900,
        overlap=150
    ):
        output = []

        for page in pages:
            for index, text in enumerate(
                chunk_text(page["text"], chunk_size, overlap)
            ):
                output.append({
                    "chunk_id": f"{document_id}_{page['page_number']}_{index}",
                    "document_id": document_id,
                    "page_number": page["page_number"],
                    "chunk_text": text,
                    "filename": filename
                })

        return output
