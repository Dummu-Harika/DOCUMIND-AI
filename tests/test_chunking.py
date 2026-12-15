import pytest
from app.services.chunking_service import chunk_text

def test_empty_text_returns_no_chunks(): assert chunk_text("  ") == []
def test_chunking_preserves_all_text():
    text="abcdefghijklmnopqrstuvwxyz"
    chunks=chunk_text(text, 10, 3)
    assert chunks[0] == text[:10]
    assert chunks[-1].endswith(text[-1])
    assert ''.join([chunks[0]] + [c[3:] for c in chunks[1:]]) == text

def test_overlap_is_present():
    chunks=chunk_text("0123456789abcdefghij", 10, 3)
    assert chunks[0][-3:] == chunks[1][:3]

def test_invalid_chunk_parameters():
    with pytest.raises(ValueError): chunk_text("abc", 5, 5)
