class RetrievalService:
    def __init__(self, embedding_service, vector_service, top_k=5, threshold=""):
        self.embedding_service=embedding_service; self.vector_service=vector_service; self.top_k=int(top_k)
        self.threshold=float(threshold) if threshold not in (None, "") else None

    def retrieve(self, question, document_id=None):
        query_vector=self.embedding_service.embed_query(question)
        rows=self.vector_service.query(query_vector, self.top_k, document_id)
        if self.threshold is not None:
            rows=[r for r in rows if r["distance"] <= self.threshold]
        return rows
