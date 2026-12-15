from threading import Lock

class EmbeddingServiceError(RuntimeError):
    pass

class EmbeddingService:
    """Lazy-loads one SentenceTransformer model per service instance."""
    def __init__(self, model_name: str):
        self.model_name=model_name
        self._model=None
        self._lock=Lock()
        self._dimension=None

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer
                        self._model=SentenceTransformer(self.model_name)
                        self._dimension=self._model.get_sentence_embedding_dimension()
                    except Exception as exc:
                        raise EmbeddingServiceError("Could not load the embedding model. Check the model name and network/cache access.") from exc
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts: return []
        try:
            vectors=self._get_model().encode(texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
            result=vectors.tolist() if hasattr(vectors, "tolist") else vectors
            if any(len(v) != self._dimension for v in result):
                raise EmbeddingServiceError("Embedding dimension validation failed.")
            return result
        except EmbeddingServiceError: raise
        except Exception as exc: raise EmbeddingServiceError("Embedding generation failed.") from exc

    def embed_query(self, text: str) -> list[float]:
        vectors=self.embed_documents([text])
        return vectors[0]
