import logging
import os
from pathlib import Path
from threading import Lock

DEFAULT_ONNX_MODELS = {
    "sentence-transformers/all-MiniLM-L6-v2",
    "all-MiniLM-L6-v2",
}


class EmbeddingServiceError(RuntimeError):
    pass


class _ONNXMiniLMEmbedder:
    """Lightweight CPU ONNX Runtime embedder matching all-MiniLM-L6-v2."""

    DIMENSION = 384

    def __init__(self):
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("OMP_NUM_THREADS", "1")
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        os.environ.setdefault("MKL_NUM_THREADS", "1")
        os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

        import numpy as np
        import onnxruntime as ort
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
        from tokenizers import Tokenizer

        self._np = np

        helper = ONNXMiniLM_L6_V2()
        helper._download_model_if_not_exists()

        model_dir = Path(helper.DOWNLOAD_PATH) / helper.EXTRACTED_FOLDER_NAME

        self._tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self._tokenizer.no_padding()
        self._tokenizer.enable_truncation(max_length=256)

        session_options = ort.SessionOptions()
        session_options.intra_op_num_threads = 1
        session_options.inter_op_num_threads = 1
        session_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        session_options.enable_cpu_mem_arena = False
        session_options.enable_mem_pattern = False
        session_options.log_severity_level = 3
        session_options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        session_options.add_session_config_entry("session.inter_op.allow_spinning", "0")

        self._session = ort.InferenceSession(
            str(model_dir / "model.onnx"),
            providers=["CPUExecutionProvider"],
            sess_options=session_options,
        )

    def get_sentence_embedding_dimension(self) -> int:
        return self.DIMENSION

    def encode(
        self,
        texts: list[str],
        batch_size: int = 8,
        convert_to_numpy: bool = True,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ):
        np = self._np
        # Tokenize sequentially to avoid Rust Rayon thread-pool contention on 0.1 CPU.
        encoded = [self._tokenizer.encode(text) for text in texts]
        max_len = max(len(item.ids) for item in encoded)

        input_ids = np.array(
            [item.ids + [0] * (max_len - len(item.ids)) for item in encoded],
            dtype=np.int64,
        )
        attention_mask = np.array(
            [
                item.attention_mask + [0] * (max_len - len(item.attention_mask))
                for item in encoded
            ],
            dtype=np.int64,
        )
        token_type_ids = np.array(
            [
                item.type_ids + [0] * (max_len - len(item.type_ids))
                for item in encoded
            ],
            dtype=np.int64,
        )

        token_embeddings = self._session.run(
            None,
            {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
                "token_type_ids": token_type_ids,
            },
        )[0]

        mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
        summed = np.sum(token_embeddings * mask_expanded, axis=1)
        counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
        embeddings = summed / counts

        if normalize_embeddings:
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            norms[norms == 0] = 1e-12
            embeddings = embeddings / norms

        return embeddings if convert_to_numpy else embeddings.tolist()


class EmbeddingService:
    """Lazy-loads and reuses one CPU-based embedding model."""

    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._lock = Lock()
        self._dimension = None
        self.batch_size = 8

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        if self.model_name in DEFAULT_ONNX_MODELS:
                            logging.info(
                                "Loading ONNX embedding model: %s",
                                self.model_name,
                            )
                            self._model = _ONNXMiniLMEmbedder()
                        else:
                            os.environ.setdefault("OMP_NUM_THREADS", "1")
                            os.environ.setdefault("MKL_NUM_THREADS", "1")
                            import torch
                            from sentence_transformers import SentenceTransformer

                            torch.set_num_threads(1)
                            logging.info(
                                "Loading SentenceTransformer model: %s",
                                self.model_name,
                            )
                            self._model = SentenceTransformer(
                                self.model_name,
                                device="cpu",
                            )

                        self._dimension = (
                            self._model.get_sentence_embedding_dimension()
                        )
                        logging.info(
                            "Embedding model ready (dimension=%s)",
                            self._dimension,
                        )

                    except Exception as exc:
                        logging.exception("Failed to load embedding model")
                        raise EmbeddingServiceError(
                            "Could not load the embedding model. "
                            "Check the model name and network/cache access."
                        ) from exc

        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        try:
            model = self._get_model()
            result = []

            # Process smaller batches to reduce peak memory usage.
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start:start + self.batch_size]

                vectors = model.encode(
                    batch,
                    batch_size=self.batch_size,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )

                batch_result = (
                    vectors.tolist()
                    if hasattr(vectors, "tolist")
                    else list(vectors)
                )

                if any(
                    len(vector) != self._dimension
                    for vector in batch_result
                ):
                    raise EmbeddingServiceError(
                        "Embedding dimension validation failed."
                    )

                result.extend(batch_result)

                del vectors
                del batch_result

            return result

        except EmbeddingServiceError:
            raise
        except Exception as exc:
            logging.exception("Embedding generation failed")
            raise EmbeddingServiceError(
                "Embedding generation failed."
            ) from exc

    def embed_query(self, text: str) -> list[float]:
        vectors = self.embed_documents([text])
        return vectors[0]