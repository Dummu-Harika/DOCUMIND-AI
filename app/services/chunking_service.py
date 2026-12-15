def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    """Split text into overlapping character windows without dropping characters."""
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Require chunk_size > overlap >= 0.")
    text = text or ""
    if not text:
        return []
    chunks=[]
    start=0
    while start < len(text):
        end=min(start + chunk_size, len(text))
        piece=text[start:end]
        if piece.strip():
            chunks.append(piece)
        if end == len(text):
            break
        start=end-overlap
    return chunks
