from flask import Blueprint, current_app, jsonify
health_bp = Blueprint("health", __name__)

@health_bp.get("/health")
def health():
    return jsonify(status="ok", vector_store="configured", llm_key_configured=bool(current_app.config.get("GROQ_API_KEY"))), 200
