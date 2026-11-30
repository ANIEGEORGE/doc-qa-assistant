def split_text(text: str, chunk_size: int = 300, overlap: int = 60) -> list[str]:
    """Split text into overlapping chunks that start and end on word boundaries."""
    if not 0 <= overlap < chunk_size // 2:
        raise ValueError("overlap must be less than half of chunk_size")

    text = " ".join(text.split())  # tidy up spaces and line breaks
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # try to cut at a space, not in the middle of a word
            space = text.rfind(" ", start, end + 1)
            if space > start + chunk_size // 2:
                end = space
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
        # if we landed inside a word, move forward to the next word
        if text[start - 1] != " ":
            next_space = text.find(" ", start, end)
            if next_space != -1:
                start = next_space + 1
    return chunks
