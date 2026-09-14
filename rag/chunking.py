def chunk_text(text, chunk_size=500, overlap=50):
    """
    Split text into overlapping chunks.

    chunk_size:
        Maximum approximate number of characters in each chunk.

    overlap:
        Number of characters shared between consecutive chunks.
    """

    chunks = []

    start = 0
    text_length = len(text)

    while start < text_length:
        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start = end - overlap

    return chunks