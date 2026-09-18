import os
import fitz

from rag.embeddings import create_embeddings
from rag.faiss_store import FAISSStore
from rag.llm import generate_answer


# -----------------------------
# Knowledge Base Cache
# -----------------------------
knowledge_base_cache = {}


# -----------------------------
# Build Knowledge Base
# -----------------------------
def build_knowledge_base(material):

    # If this PDF is already processed,
    # return the existing FAISS store
    if material in knowledge_base_cache:
        return knowledge_base_cache[material]

    pdf_folder = "uploads"

    # Use only the selected PDF
    pdf_file = os.path.join(pdf_folder, material)

    if not os.path.exists(pdf_file):
        raise ValueError(
            f"Selected study material not found: {material}"
        )

    # Extract text from selected PDF
    document = fitz.open(pdf_file)

    all_text = ""

    for page in document:
        all_text += page.get_text() + "\n"

    document.close()

    if not all_text.strip():
        raise ValueError(
            "Selected PDF contains no readable text."
        )

    # -----------------------------
    # Create Chunks
    # -----------------------------
    chunks = []

    chunk_size = 500
    overlap = 50

    start = 0

    while start < len(all_text):

        end = start + chunk_size

        chunk = all_text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start = end - overlap

    # -----------------------------
    # Create Embeddings
    # -----------------------------
    embeddings = create_embeddings(chunks)

    # -----------------------------
    # Create FAISS Store
    # -----------------------------
    store = FAISSStore(embeddings.shape[1])

    store.add_embeddings(
        embeddings,
        chunks
    )

    # Save store in cache
    knowledge_base_cache[material] = store

    return store


# -----------------------------
# Ask Question
# -----------------------------
def ask_question(store, question):

    # Create embedding for user's question
    query_embedding = create_embeddings([question])

    # Search relevant chunks
    results = store.search(
        query_embedding,
        top_k=3
    )

    # Combine retrieved chunks
    context = "\n\n".join(
        result["text"]
        for result in results
    )

    # Generate answer using LLM
    answer = generate_answer(
        question,
        context
    )

    return {
        "question": question,
        "answer": answer,
        "sources": results
    }