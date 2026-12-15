from .retrieval_service import RetrievalService

class RAGService:
    def __init__(self, embedding_service, vector_service, llm_service, top_k=5, threshold=""):
        self.retriever=RetrievalService(embedding_service, vector_service, top_k, threshold)
        self.llm=llm_service
    def answer(self, question, document_id=None):
        chunks=self.retriever.retrieve(question, document_id)
        context="\n\n".join(f"[Source: {c['metadata']['filename']}, page {c['metadata']['page_number']}]\n{c['chunk_text']}" for c in chunks)
        if not chunks:
            return {"answer":"The available document context does not contain sufficient information to answer this question.","sources":[]}
        answer=self.llm.generate(question, context)
        seen=set(); sources=[]
        for chunk in chunks:
            meta=chunk["metadata"]; key=(meta["document_id"],meta["page_number"])
            if key not in seen:
                seen.add(key); sources.append({"document_id":meta["document_id"],"filename":meta["filename"],"page_number":meta["page_number"],"distance":round(float(chunk["distance"]),4)})
        return {"answer":answer,"sources":sources}
