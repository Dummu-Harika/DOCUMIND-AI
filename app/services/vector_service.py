
import chromadb
from chromadb.config import Settings


class VectorServiceError(RuntimeError):
    pass


class VectorService:

    def __init__(self, persist_path: str, collection_name="pdf_documents"):
        try:
            self.client = chromadb.PersistentClient(
                path=persist_path,
                settings=Settings(anonymized_telemetry=False)
            )

            self.collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"}
            )

        except Exception as exc:
            raise VectorServiceError(
                "Could not initialize the local ChromaDB database."
            ) from exc

    def add_chunks(self, chunks, embeddings):
        if not chunks:
            return

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Each chunk must have one embedding."
            )

        try:
            self.collection.upsert(
                ids=[chunk["chunk_id"] for chunk in chunks],
                documents=[
                    chunk["chunk_text"] for chunk in chunks
                ],
                embeddings=embeddings,
                metadatas=[
                    {
                        "document_id": chunk["document_id"],
                        "filename": chunk["filename"],
                        "page_number": chunk["page_number"]
                    }
                    for chunk in chunks
                ]
            )

        except Exception as exc:
            raise VectorServiceError(
                "Could not store document vectors."
            ) from exc

    def query(self, embedding, top_k=5, document_id=None):
        if self.collection.count() == 0:
            return []

        where = (
            {"document_id": document_id}
            if document_id else None
        )

        try:
            result = self.collection.query(
                query_embeddings=[embedding],
                n_results=min(
                    top_k,
                    self.collection.count()
                ),
                where=where,
                include=[
                    "documents",
                    "metadatas",
                    "distances"
                ]
            )

            rows = []

            for i, text in enumerate(
                result.get("documents", [[]])[0]
            ):
                rows.append({
                    "chunk_text": text,
                    "metadata": result["metadatas"][0][i],
                    "distance": result["distances"][0][i]
                })

            return rows

        except Exception as exc:
            raise VectorServiceError(
                "Vector search failed."
            ) from exc

    def get_document_chunks(self, document_id):
        """
        Retrieve every stored text chunk for one PDF.

        Results are sorted by page number and then by
        the chunk index encoded in the chunk ID.
        """

        try:
            result = self.collection.get(
                where={"document_id": document_id},
                include=["documents", "metadatas"]
            )

            ids = result.get("ids", [])
            documents = result.get("documents", []) or []
            metadatas = result.get("metadatas", []) or []

            chunks = []

            for index, chunk_id in enumerate(ids):
                metadata = metadatas[index] or {}
                text = documents[index] or ""

                if not text.strip():
                    continue

                # Chunk IDs follow:
                # document_id_page_number_chunk_index
                try:
                    parts = chunk_id.rsplit("_", 2)
                    chunk_index = int(parts[-1])
                except (ValueError, IndexError):
                    chunk_index = index

                chunks.append({
                    "chunk_id": chunk_id,
                    "chunk_text": text,
                    "metadata": metadata,
                    "_chunk_index": chunk_index
                })

            chunks.sort(
                key=lambda item: (
                    int(item["metadata"].get("page_number", 0)),
                    item["_chunk_index"]
                )
            )

            for chunk in chunks:
                chunk.pop("_chunk_index", None)

            return chunks

        except Exception as exc:
            raise VectorServiceError(
                "Could not retrieve document chunks."
            ) from exc

    def delete_document(self, document_id):
        try:
            self.collection.delete(
                where={"document_id": document_id}
            )

        except Exception as exc:
            raise VectorServiceError(
                "Could not delete document vectors."
            ) from exc

    def count(self):
        return self.collection.count()
