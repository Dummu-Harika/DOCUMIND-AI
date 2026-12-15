
import logging
import os
from pathlib import Path

# Configure single-thread / passive-wait execution before importing native
# extensions (chromadb, numpy, onnxruntime, tokenizers).
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")
os.environ.setdefault("RAYON_NUM_THREADS", "1")
os.environ.setdefault("TOKIO_WORKER_THREADS", "1")

from flask import (
    Flask,
    jsonify,
    render_template,
    request
)

from werkzeug.exceptions import RequestEntityTooLarge
from dotenv import load_dotenv

from config import Config

from .services.embedding_service import EmbeddingService
from .services.vector_service import VectorService
from .services.pdf_service import PDFService
from .services.rag_service import RAGService
from .services.llm_service import LLMService
from .services.document_registry import DocumentRegistry
from .services.conversation_service import ConversationService

from .routes.documents import documents_bp
from .routes.chat import chat_bp
from .routes.health import health_bp


def create_app(test_config=None):

    load_dotenv()

    app = Flask(
        __name__,
        instance_relative_config=True
    )

    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    # ==========================================
    # CREATE DIRECTORIES
    # ==========================================

    upload_folder = Path(
        app.config["UPLOAD_FOLDER"]
    ).resolve()

    upload_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    chroma_folder = Path(
        app.config["CHROMA_PATH"]
    ).resolve()

    chroma_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    Path(app.instance_path).mkdir(
        parents=True,
        exist_ok=True
    )

    print("\n========== STORAGE CONFIGURATION ==========")
    print("UPLOAD FOLDER:", upload_folder)
    print("UPLOAD FOLDER EXISTS:", upload_folder.is_dir())
    print("CHROMA FOLDER:", chroma_folder)
    print("===========================================\n")

    # ==========================================
    # LOGGING
    # ==========================================

    logging.basicConfig(
        level=getattr(
            logging,
            str(
                app.config.get(
                    "LOG_LEVEL",
                    "INFO"
                )
            ).upper(),
            logging.INFO
        )
    )

    # ==========================================
    # INITIALIZE SERVICES
    # ==========================================

    embedding = (
        app.config.get("EMBEDDING_SERVICE")
        or EmbeddingService(
            app.config["EMBEDDING_MODEL"]
        )
    )

    vector = (
        app.config.get("VECTOR_SERVICE")
        or VectorService(
            app.config["CHROMA_PATH"]
        )
    )

    pdf = PDFService()

    llm = (
        app.config.get("LLM_SERVICE")
        or LLMService(
            app.config["GROQ_API_KEY"],
            app.config["GROQ_MODEL"]
        )
    )

    rag = RAGService(
        embedding,
        vector,
        llm,
        top_k=app.config["TOP_K"],
        threshold=app.config["SIMILARITY_THRESHOLD"]
    )

    # ==========================================
    # DOCUMENT REGISTRY
    # ==========================================

    registry = (
        app.config.get("DOCUMENT_REGISTRY")
        or DocumentRegistry(
            str(
                Path(app.instance_path)
                / "documents.json"
            )
        )
    )

    # ==========================================
    # CONVERSATION SERVICE
    # ==========================================

    conversation_db = app.config.get(
        "CHAT_HISTORY_DB",
        str(
            Path(app.instance_path)
            / "chat_history.db"
        )
    )

    conversation_service = (
        app.config.get("CONVERSATION_SERVICE")
        or ConversationService(conversation_db)
    )

    # ==========================================
    # REGISTER EXTENSIONS
    # ==========================================

    app.extensions.update({
        "embedding_service": embedding,
        "vector_service": vector,
        "pdf_service": pdf,
        "llm_service": llm,
        "rag_service": rag,
        "document_registry": registry,
        "conversation_service": conversation_service
    })

    # ==========================================
    # REGISTER BLUEPRINTS
    # ==========================================

    app.register_blueprint(
        documents_bp,
        url_prefix="/api/documents"
    )

    app.register_blueprint(
        chat_bp,
        url_prefix="/api"
    )

    app.register_blueprint(
        health_bp,
        url_prefix="/api"
    )

    # ==========================================
    # MAIN PAGE
    # ==========================================

    @app.get("/")
    def index():
        return render_template("index.html")

    # ==========================================
    # ERROR HANDLERS
    # ==========================================

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):

        return jsonify(
            error="File exceeds the 20 MB upload limit."
        ), 413

    @app.errorhandler(404)
    def not_found(_error):

        if request.path.startswith("/api/"):
            return jsonify(
                error="The requested resource was not found."
            ), 404

        return "Not found", 404

    # ==========================================
    # ROUTE INFORMATION
    # ==========================================

    print("\n========== REGISTERED ROUTES ==========")
    print(app.url_map)
    print("=======================================\n")

    return app
