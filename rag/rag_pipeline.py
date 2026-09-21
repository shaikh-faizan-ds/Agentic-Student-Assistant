import os
from pathlib import Path

import fitz

from rag.embeddings import create_embeddings
from rag.faiss_store import FAISSStore
from rag.llm import generate_answer


# ============================================================
# Knowledge Base Cache
# ============================================================

# Cache by the REAL PDF path, not only by filename.
# This prevents two students having PDFs with the same filename
# from accidentally sharing the same FAISS knowledge base.
knowledge_base_cache = {}


# ============================================================
# PDF Path Resolver
# ============================================================

def _resolve_pdf_path(material):
    """
    Resolve the actual PDF path.

    Supported inputs:
    1. A full/relative PDF path
    2. A PDF filename
    3. A dict/object containing a path field

    The previous implementation only checked:
        uploads/<filename>

    That caused Ask AI to fail when the database stored the PDF
    somewhere else or when student-specific upload folders were used.
    """

    # --------------------------------------------------------
    # Extract path from common dict/object forms
    # --------------------------------------------------------

    if isinstance(material, dict):
        candidate = (
            material.get("path")
            or material.get("file_path")
            or material.get("filepath")
            or material.get("filename")
        )
    else:
        candidate = material

        # Support ORM/database objects such as:
        # material.path, material.file_path, material.filename
        for attribute in ("path", "file_path", "filepath", "filename"):
            try:
                value = getattr(material, attribute, None)
            except Exception:
                value = None

            if value:
                candidate = value
                break

    if not candidate:
        raise ValueError("No study material path or filename was provided.")

    candidate = str(candidate).strip()

    if not candidate:
        raise ValueError("Study material path or filename is empty.")

    # Normalize Windows/Unix separators.
    normalized = candidate.replace("\\", os.sep).replace("/", os.sep)

    # --------------------------------------------------------
    # 1. Try the supplied path directly
    # --------------------------------------------------------

    direct_path = Path(normalized)

    if direct_path.is_file():
        return direct_path.resolve()

    # --------------------------------------------------------
    # 2. Try relative to the project directory
    # --------------------------------------------------------

    project_path = Path.cwd() / normalized

    if project_path.is_file():
        return project_path.resolve()

    # --------------------------------------------------------
    # 3. Try uploads/<candidate>
    # --------------------------------------------------------

    uploads_dir = Path("uploads")

    uploads_path = uploads_dir / normalized

    if uploads_path.is_file():
        return uploads_path.resolve()

    # --------------------------------------------------------
    # 4. Recursively search uploads/ for the exact filename
    #
    # This supports layouts such as:
    # uploads/student_4/file.pdf
    # uploads/4/file.pdf
    # uploads/4_some_file.pdf
    # --------------------------------------------------------

    filename = Path(normalized).name

    if uploads_dir.exists():
        matches = [
            path.resolve()
            for path in uploads_dir.rglob(filename)
            if path.is_file()
        ]

        if len(matches) == 1:
            return matches[0]

        if len(matches) > 1:
            paths = "\n".join(f" - {path}" for path in matches)

            raise ValueError(
                "Multiple study materials with the same filename were found. "
                "The backend must pass the student's exact PDF path.\n"
                f"Filename: {filename}\n"
                f"Matches:\n{paths}"
            )

    raise ValueError(
        f"Selected study material not found: {filename}"
    )


# ============================================================
# Build Knowledge Base
# ============================================================

def build_knowledge_base(material):
    """
    Build a FAISS knowledge base from the selected PDF.

    The knowledge base is cached using the REAL PDF path.
    Therefore, students with different PDFs cannot accidentally
    share the same cached knowledge base just because their
    filenames are identical.
    """

    # Resolve the actual PDF first.
    pdf_path = _resolve_pdf_path(material)

    # Use the absolute path as the cache key.
    cache_key = str(pdf_path)

    # Return cached knowledge base if already processed.
    if cache_key in knowledge_base_cache:
        return knowledge_base_cache[cache_key]

    # ========================================================
    # Extract Text
    # ========================================================

    document = fitz.open(str(pdf_path))

    try:
        all_text = ""

        for page in document:
            all_text += page.get_text() + "\n"

    finally:
        document.close()

    if not all_text.strip():
        raise ValueError(
            "Selected PDF contains no readable text."
        )

    # ========================================================
    # Create Text Chunks
    # ========================================================

    chunks = []

    chunk_size = 500
    overlap = 50

    start = 0

    while start < len(all_text):

        end = start + chunk_size

        chunk = all_text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        # Move forward while maintaining overlap.
        start = end - overlap

    if not chunks:
        raise ValueError(
            "No usable text chunks were created from the PDF."
        )

    # ========================================================
    # Create Embeddings
    # ========================================================

    embeddings = create_embeddings(chunks)

    # ========================================================
    # Create FAISS Store
    # ========================================================

    store = FAISSStore(
        embeddings.shape[1]
    )

    store.add_embeddings(
        embeddings,
        chunks
    )

    # ========================================================
    # Save in Cache
    # ========================================================

    knowledge_base_cache[cache_key] = store

    return store


# ============================================================
# Clear Knowledge Base Cache
# ============================================================

def clear_knowledge_base_cache():
    """
    Clear all cached FAISS knowledge bases.

    Useful after replacing/deleting PDFs or during development.
    """

    knowledge_base_cache.clear()


def remove_from_knowledge_base_cache(material):
    """
    Remove one PDF's cached knowledge base.
    """

    try:
        pdf_path = _resolve_pdf_path(material)
        knowledge_base_cache.pop(str(pdf_path), None)
    except ValueError:
        # If the file no longer exists, there is nothing useful
        # to remove from the cache.
        pass


# ============================================================
# Ask Question
# ============================================================

def ask_question(store, question):
    """
    Search the FAISS knowledge base for relevant content
    and generate an answer using the LLM.
    """

    # ========================================================
    # Create Question Embedding
    # ========================================================

    query_embedding = create_embeddings(
        [question]
    )

    # ========================================================
    # Search Relevant Chunks
    # ========================================================

    results = store.search(
        query_embedding,
        top_k=3
    )

    # ========================================================
    # Build Context
    # ========================================================

    context = "\n\n".join(
        result["text"]
        for result in results
    )

    # ========================================================
    # Generate AI Answer
    # ========================================================

    answer = generate_answer(
        question,
        context
    )

    return {
        "question": question,
        "answer": answer,
        "sources": results
    }
