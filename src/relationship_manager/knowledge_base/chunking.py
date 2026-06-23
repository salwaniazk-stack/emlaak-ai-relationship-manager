def chunk_text(text: str) -> list[str]:
    """Split knowledge base text into retrieval-friendly chunks."""
    return [text] if text else []
