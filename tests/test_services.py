from unittest.mock import Mock, patch
import pytest
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService
from app.services.llm_service import LLMService, LLMConfigurationError

class Mocktolist:
    def __init__(self, value): self.value=value
    def tolist(self): return self.value

def test_embedding_batch():
    service=EmbeddingService('fake')
    model=Mock(); model.encode.return_value=Mocktolist([[0.1,0.2],[0.3,0.4]]); model.get_sentence_embedding_dimension.return_value=2
    service._model=model; service._dimension=2
    assert len(service.embed_documents(['a','b']))==2

def test_embedding_empty_batch(): assert EmbeddingService('fake').embed_documents([])==[]

def test_vector_insert_retrieve_delete(tmp_path):
    service=VectorService(str(tmp_path))
    chunk={'chunk_id':'id1','document_id':'doc1','page_number':1,'chunk_text':'text','filename':'a.pdf'}
    service.add_chunks([chunk],[[0.1,0.2]])
    assert service.count()==1
    assert service.query([0.1,0.2])[0]['metadata']['page_number']==1
    service.delete_document('doc1'); assert service.count()==0

def test_missing_groq_key():
    with pytest.raises(LLMConfigurationError): LLMService('', 'model').generate('q','context')
