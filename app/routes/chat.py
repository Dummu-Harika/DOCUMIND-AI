
from flask import Blueprint, current_app, jsonify, request
from ..services.llm_service import LLMConfigurationError, LLMServiceError

chat_bp = Blueprint("chat", __name__)


@chat_bp.post("/chat")
def chat():
    payload = request.get_json(silent=True) or {}

    question = payload.get("question")
    document_id = payload.get("document_id")
    conversation_id = payload.get("conversation_id")

    if not isinstance(question, str) or not question.strip():
        return jsonify(error="Question cannot be empty."), 400

    question = question.strip()

    if len(question) > 4000:
        return jsonify(error="Question is too long (maximum 4,000 characters)."), 400

    if conversation_id is not None and (
        not isinstance(conversation_id, str) or not conversation_id.strip()
    ):
        return jsonify(error="Invalid conversation ID."), 400

    if document_id and not current_app.extensions["document_registry"].contains(document_id):
        return jsonify(error="Selected document was not found."), 404

    try:
        result = current_app.extensions["rag_service"].answer(
            question,
            document_id=document_id
        )

        conversation_service = current_app.extensions["conversation_service"]

        try:
            saved_conversation_id = conversation_service.save_exchange(
                conversation_id=conversation_id,
                question=question,
                answer=result["answer"],
                sources=result["sources"]
            )
        except ValueError:
            return jsonify(error="Conversation was not found. Start a new chat."), 404

        return jsonify(
            conversation_id=saved_conversation_id,
            answer=result["answer"],
            sources=result["sources"]
        ), 200

    except LLMConfigurationError as exc:
        return jsonify(error=str(exc)), 503

    except LLMServiceError as exc:
        return jsonify(error=str(exc)), 502

    except Exception:
        import logging
        logging.exception("Chat request failed")
        return jsonify(error="Unable to process this question right now."), 500


@chat_bp.get("/conversations")
def list_conversations():
    service = current_app.extensions["conversation_service"]
    return jsonify(conversations=service.list_conversations()), 200


@chat_bp.get("/conversations/<conversation_id>")
def get_conversation(conversation_id):
    service = current_app.extensions["conversation_service"]
    conversation = service.get_conversation(conversation_id)

    if conversation is None:
        return jsonify(error="Conversation not found."), 404

    return jsonify(conversation=conversation), 200


@chat_bp.delete("/conversations/<conversation_id>")
def delete_conversation(conversation_id):
    service = current_app.extensions["conversation_service"]

    deleted = service.delete_conversation(conversation_id)

    if not deleted:
        return jsonify(error="Conversation not found."), 404

    return jsonify(message="Conversation deleted successfully."), 200
