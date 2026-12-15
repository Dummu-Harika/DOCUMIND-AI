import gc
import logging
import os

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
    send_file
)

from werkzeug.utils import secure_filename

from ..utils.validation import (
    validate_pdf_upload,
    make_document_id
)

from ..services.pdf_service import PDFProcessingError

from ..services.llm_service import (
    LLMConfigurationError,
    LLMServiceError,
    SUMMARY_INSTRUCTIONS,
    SUMMARY_LENGTHS
)


documents_bp = Blueprint("documents", __name__)


# ==========================================
# COMMON UPLOAD FOLDER
# ==========================================

def get_upload_folder():

    upload_folder = os.path.abspath(
        current_app.config["UPLOAD_FOLDER"]
    )

    os.makedirs(
        upload_folder,
        exist_ok=True
    )

    return upload_folder


# ==========================================
# UPLOAD PDF
# ==========================================

@documents_bp.post("/upload")
def upload_document():

    if "file" not in request.files:
        return jsonify(
            error="Choose a PDF file to upload."
        ), 400

    uploaded = request.files["file"]

    valid, message = validate_pdf_upload(
        uploaded,
        current_app.config["MAX_CONTENT_LENGTH"]
    )

    if not valid:
        return jsonify(error=message), 400

    doc_id = make_document_id()

    safe_name = (
        secure_filename(uploaded.filename or "document.pdf")
        or "document.pdf"
    )

    upload_folder = get_upload_folder()

    path = os.path.join(
        upload_folder,
        doc_id + "_" + safe_name
    )

    upload_succeeded = False

    try:

        # 1. Save original PDF.
        uploaded.save(path)

        logging.info("PDF SAVE PATH: %s", path)
        logging.info(
            "PDF FILE EXISTS: %s",
            os.path.isfile(path)
        )

        if not os.path.isfile(path):
            raise OSError("PDF file was not saved.")

        # 2. Extract PDF pages.
        logging.info("EXTRACTING PDF PAGES: %s", safe_name)
        pages = current_app.extensions[
            "pdf_service"
        ].extract_pages(path)

        if not any(page["text"] for page in pages):
            return jsonify(
                error=(
                    "No extractable text was found. "
                    "This may be a scanned PDF; OCR is not enabled."
                )
            ), 422

        page_count = len(pages)

        logging.info(
            "PDF PAGE COUNT: %s",
            page_count
        )

        # 3. Generate chunks.
        chunks = current_app.extensions[
            "pdf_service"
        ].chunk_pages(
            pages,
            doc_id,
            safe_name,
            current_app.config["CHUNK_SIZE"],
            current_app.config["CHUNK_OVERLAP"]
        )

        del pages

        if not chunks:
            return jsonify(
                error="The PDF did not contain usable text."
            ), 422

        chunk_count = len(chunks)

        logging.info(
            "PDF CHUNK COUNT: %s",
            chunk_count
        )

        # 4. Get embedding and vector services.
        embedding_service = current_app.extensions[
            "embedding_service"
        ]

        vector_service = current_app.extensions[
            "vector_service"
        ]

        # 5. Generate embeddings and store in batches.
        batch_size = 8

        for start in range(0, chunk_count, batch_size):

            batch_chunks = chunks[
                start:start + batch_size
            ]

            logging.info(
                "PROCESSING CHUNKS: %s to %s of %s",
                start + 1,
                start + len(batch_chunks),
                chunk_count
            )

            batch_embeddings = embedding_service.embed_documents(
                [
                    chunk["chunk_text"]
                    for chunk in batch_chunks
                ]
            )

            logging.info(
                "EMBEDDING BATCH %s-%s COMPLETE",
                start + 1,
                start + len(batch_chunks)
            )

            vector_service.add_chunks(
                batch_chunks,
                batch_embeddings
            )

            logging.info(
                "CHROMA UPSERT BATCH %s-%s COMPLETE",
                start + 1,
                start + len(batch_chunks)
            )

            del batch_embeddings
            del batch_chunks

        del chunks
        gc.collect()

        # 6. Prepare document metadata.
        metadata = {
            "document_id": doc_id,
            "filename": safe_name,
            "page_count": page_count,
            "chunk_count": chunk_count
        }

        # 7. Register document.
        current_app.extensions[
            "document_registry"
        ].add(metadata)

        # 8. Keep original PDF.
        upload_succeeded = True

        logging.info(
            "PDF INDEXING COMPLETED: %s",
            safe_name
        )

        return jsonify(
            message="PDF uploaded and indexed successfully.",
            document=metadata
        ), 201

    except PDFProcessingError as exc:

        logging.exception("PDF processing failed")

        return jsonify(error=str(exc)), 422

    except Exception:

        logging.exception("Document indexing failed")

        try:
            current_app.extensions[
                "vector_service"
            ].delete_document(doc_id)

        except Exception:
            logging.exception(
                "Could not clean up indexed chunks"
            )

        return jsonify(
            error=(
                "The document could not be indexed. "
                "Check server logs for details."
            )
        ), 500

    finally:

        if not upload_succeeded and os.path.exists(path):

            try:
                os.remove(path)

            except OSError:
                logging.exception(
                    "Could not remove failed PDF upload"
                )


# ==========================================
# OPEN ORIGINAL PDF
# ==========================================

@documents_bp.get("/<document_id>/file")
def open_document_file(document_id):

    registry = current_app.extensions[
        "document_registry"
    ]

    doc = registry.get(document_id)

    if not doc:
        return jsonify(
            error="Document not found."
        ), 404

    safe_name = secure_filename(
        doc.get("filename", "")
    )

    if not safe_name:
        return jsonify(
            error="Invalid document filename."
        ), 400

    upload_folder = get_upload_folder()

    file_path = os.path.join(
        upload_folder,
        document_id + "_" + safe_name
    )

    logging.info(
        "REQUESTED PDF PATH: %s",
        file_path
    )

    logging.info(
        "REQUESTED PDF EXISTS: %s",
        os.path.isfile(file_path)
    )

    if not os.path.isfile(file_path):
        return jsonify(
            error=(
                "Original PDF file is unavailable. "
                "Please upload this document again."
            )
        ), 404

    return send_file(
        file_path,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=safe_name
    )


# ==========================================
# LIST DOCUMENTS
# ==========================================

@documents_bp.get("/")
def list_documents():

    registry = current_app.extensions[
        "document_registry"
    ]

    return jsonify(
        documents=registry.all()
    ), 200


# ==========================================
# GET DOCUMENT DETAILS
# ==========================================

@documents_bp.get("/<document_id>")
def get_document(document_id):

    doc = current_app.extensions[
        "document_registry"
    ].get(document_id)

    if not doc:
        return jsonify(
            error="Document not found."
        ), 404

    return jsonify(
        document=doc
    ), 200


# ==========================================
# AI SUGGESTED QUESTIONS
# ==========================================

@documents_bp.get("/<document_id>/suggested-questions")
def suggested_questions(document_id):

    registry = current_app.extensions[
        "document_registry"
    ]

    doc = registry.get(document_id)

    if not doc:
        return jsonify(
            error="Document not found."
        ), 404

    try:

        chunks = current_app.extensions[
            "vector_service"
        ].get_document_chunks(document_id)

        if not chunks:
            return jsonify(
                error=(
                    "No indexed text was found for this PDF. "
                    "Please upload the document again."
                )
            ), 404

        questions = current_app.extensions[
            "llm_service"
        ].generate_suggested_questions(
            chunks=chunks,
            count=5
        )

        return jsonify({

            "message": "Suggested questions generated successfully.",

            "document_id": document_id,

            "filename": doc.get(
                "filename",
                "PDF"
            ),

            "questions": questions

        }), 200

    except LLMConfigurationError as exc:

        return jsonify(error=str(exc)), 503

    except LLMServiceError as exc:

        logging.exception(
            "Suggested question generation failed"
        )

        return jsonify(error=str(exc)), 502

    except Exception:

        logging.exception(
            "Unexpected suggested questions error"
        )

        return jsonify(
            error="Could not generate suggested questions."
        ), 500


# ==========================================
# SUMMARIZE PDF
# ==========================================

@documents_bp.post("/<document_id>/summarize")
def summarize_document(document_id):

    registry = current_app.extensions[
        "document_registry"
    ]

    doc = registry.get(document_id)

    if not doc:
        return jsonify(
            error="Document not found."
        ), 404

    data = request.get_json(silent=True) or {}

    summary_type = data.get(
        "summary_type",
        "complete"
    )

    summary_length = data.get(
        "summary_length",
        "medium"
    )

    if summary_type not in SUMMARY_INSTRUCTIONS:
        return jsonify(
            error="Invalid summary type selected."
        ), 400

    if summary_length not in SUMMARY_LENGTHS:
        return jsonify(
            error="Invalid summary length selected."
        ), 400

    try:

        chunks = current_app.extensions[
            "vector_service"
        ].get_document_chunks(document_id)

        if not chunks:
            return jsonify(
                error=(
                    "No indexed text was found for this PDF. "
                    "Please upload this document again."
                )
            ), 404

        summary = current_app.extensions[
            "llm_service"
        ].summarize(
            chunks=chunks,
            summary_type=summary_type,
            summary_length=summary_length
        )

        return jsonify({

            "message": "Summary generated successfully.",

            "document_id": document_id,

            "filename": doc.get(
                "filename",
                "PDF"
            ),

            "summary_type": summary_type,

            "summary_length": summary_length,

            "summary": summary,

            "page_count": doc.get(
                "page_count",
                0
            )

        }), 200

    except LLMConfigurationError as exc:

        return jsonify(error=str(exc)), 503

    except LLMServiceError as exc:

        logging.exception("PDF summarization failed")

        return jsonify(error=str(exc)), 502

    except Exception:

        logging.exception(
            "Unexpected summarization error"
        )

        return jsonify(
            error="Could not summarize this PDF."
        ), 500


# ==========================================
# DELETE DOCUMENT
# ==========================================

@documents_bp.delete("/<document_id>")
def delete_document(document_id):

    registry = current_app.extensions[
        "document_registry"
    ]

    doc = registry.get(document_id)

    if not doc:
        return jsonify(
            error="Document not found."
        ), 404

    safe_name = secure_filename(
        doc.get("filename", "")
    )

    upload_folder = get_upload_folder()

    file_path = None

    if safe_name:
        file_path = os.path.join(
            upload_folder,
            document_id + "_" + safe_name
        )

    try:

        # 1. Delete vector chunks.
        current_app.extensions[
            "vector_service"
        ].delete_document(document_id)

        # 2. Delete metadata.
        registry.delete(document_id)

        # 3. Delete original PDF.
        if file_path and os.path.isfile(file_path):

            try:
                os.remove(file_path)

            except OSError:
                logging.exception(
                    "Original PDF could not be removed"
                )

        return jsonify(
            message=(
                "Document, original PDF and indexed chunks "
                "were deleted."
            )
        ), 200

    except Exception:

        logging.exception(
            "Document deletion failed"
        )

        return jsonify(
            error="Could not delete document data."
        ), 500