import os

_model = None

def get_embedding_model():
    global _model
    if _model is None:
        try:
            import torch
            torch.set_num_threads(min(8, os.cpu_count() or 4))
        except Exception:
            pass
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


# -----------------------------
# Create Embeddings
# -----------------------------

def create_embeddings(text_chunks):
    """
    Convert text chunks into numerical
    embedding vectors.
    """

    if not text_chunks:
        return []

    model = get_embedding_model()
    embeddings = model.encode(
        text_chunks,
        batch_size=64,
        convert_to_numpy=True,
        show_progress_bar=False
    )

    return embeddings