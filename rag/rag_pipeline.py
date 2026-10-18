import os
import re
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
# PDF Chunk Extraction with Metadata & Unit Detection
# ============================================================

def _detect_unit(text_sample, filename=""):
    """
    Detect unit number or title from filename or text (e.g. Unit 1, Unit 2, Module 3).
    """
    combined = f"{filename} {text_sample}".lower()
    match = re.search(r'\b(unit|module|chapter)\s*([0-9ivxlcdm]+)\b', combined, re.IGNORECASE)
    if match:
        return f"{match.group(1).capitalize()} {match.group(2).upper()}"
    return None


def extract_pdf_chunks_with_metadata(
    material_obj,
    student_id=None,
    subject=None,
    chunk_size=500,
    overlap=50
):
    """
    Extract text chunks and per-chunk rich metadata from a single PDF.
    Metadata includes:
    - student_id
    - subject
    - material_id
    - filename
    - path
    - page
    - unit (if detected)
    """
    pdf_path = _resolve_pdf_path(material_obj)
    filename = getattr(material_obj, "filename", Path(pdf_path).name)
    material_id = getattr(material_obj, "id", None)
    if not subject:
        subject = getattr(material_obj, "subject", "")
    if not student_id:
        student_id = getattr(material_obj, "student_id", None)

    doc = fitz.open(str(pdf_path))
    chunks = []
    metadata_list = []

    try:
        current_detected_unit = _detect_unit("", filename)

        for page_num, page in enumerate(doc, start=1):
            page_text = page.get_text()
            if not page_text or not page_text.strip():
                continue

            page_unit = _detect_unit(page_text[:400], filename) or current_detected_unit
            if page_unit:
                current_detected_unit = page_unit

            start = 0
            while start < len(page_text):
                end = start + chunk_size
                chunk = page_text[start:end].strip()
                if chunk:
                    chunks.append(chunk)
                    metadata_list.append({
                        "student_id": student_id,
                        "subject": subject,
                        "material_id": material_id,
                        "filename": filename,
                        "path": str(pdf_path),
                        "page": page_num,
                        "unit": current_detected_unit or "General"
                    })
                start = end - overlap

    finally:
        doc.close()

    return chunks, metadata_list


# ============================================================
# Build Knowledge Base (Single PDF - Backward Compatible)
# ============================================================

def build_knowledge_base(material):
    """
    Build a FAISS knowledge base from the selected PDF.
    Maintained for backward compatibility.
    """
    pdf_path = _resolve_pdf_path(material)
    cache_key = str(pdf_path)

    if cache_key in knowledge_base_cache:
        return knowledge_base_cache[cache_key]

    chunks, metadata_list = extract_pdf_chunks_with_metadata(material)

    if not chunks:
        raise ValueError("Selected PDF contains no readable text.")

    embeddings = create_embeddings(chunks)
    store = FAISSStore(embeddings.shape[1])
    store.add_embeddings(embeddings, chunks, metadata_list)

    knowledge_base_cache[cache_key] = store
    return store


# ============================================================
# Build Multi-PDF Knowledge Base for Student & Subject
# ============================================================

def build_multi_pdf_knowledge_base(materials_list, student_id=None, subject=None):
    """
    Build or retrieve a unified FAISS knowledge base containing chunks
    from ALL study materials assigned to a student and subject.

    Each chunk retains metadata: student_id, subject, filename, page, unit.
    """
    if not materials_list:
        raise ValueError("No study materials provided for this subject.")

    # Create composite cache key using student_id, subject, and sorted material IDs/paths
    sorted_paths = []
    for m in materials_list:
        try:
            sorted_paths.append(str(_resolve_pdf_path(m)))
        except Exception:
            sorted_paths.append(str(getattr(m, "id", getattr(m, "filename", ""))))
    sorted_paths.sort()

    cache_key = f"multi_{student_id}_{subject}_{hash(tuple(sorted_paths))}"

    if cache_key in knowledge_base_cache:
        return knowledge_base_cache[cache_key]

    all_chunks = []
    all_metadata = []

    for mat in materials_list:
        try:
            mat_chunks, mat_meta = extract_pdf_chunks_with_metadata(
                mat,
                student_id=student_id,
                subject=subject
            )
            all_chunks.extend(mat_chunks)
            all_metadata.extend(mat_meta)
        except Exception as e:
            # If one PDF has corrupt formatting, log and continue with remaining PDFs
            print(f"[WARN] Error reading material {getattr(mat, 'filename', mat)}: {e}")

    if not all_chunks:
        raise ValueError("None of the uploaded study materials contain readable text.")

    embeddings = create_embeddings(all_chunks)
    store = FAISSStore(embeddings.shape[1])
    store.add_embeddings(embeddings, all_chunks, all_metadata)

    knowledge_base_cache[cache_key] = store
    return store


# ============================================================
# Clear Knowledge Base Cache
# ============================================================

def clear_knowledge_base_cache():
    """
    Clear all cached FAISS knowledge bases.
    """
    knowledge_base_cache.clear()


def remove_from_knowledge_base_cache(material=None, student_id=None, subject=None):
    """
    Remove cached knowledge bases matching a PDF or student-subject composite.
    """
    if material is not None:
        try:
            pdf_path = _resolve_pdf_path(material)
            knowledge_base_cache.pop(str(pdf_path), None)
        except ValueError:
            pass

    # Also invalidate any multi-pdf cache entries for this student/subject
    if student_id is not None or subject is not None:
        keys_to_remove = []
        for k in knowledge_base_cache:
            if student_id and f"multi_{student_id}_" in k:
                keys_to_remove.append(k)
            elif subject and f"_{subject}_" in k:
                keys_to_remove.append(k)
        for k in keys_to_remove:
            knowledge_base_cache.pop(k, None)


# ============================================================
# Ask Question (Multi-PDF & Unit-Level Aware)
# ============================================================

def ask_question(store, question, conversation_history=None, filter_metadata=None):
    """
    Search the FAISS knowledge base across all permitted documents,
    filter by student_id and subject, prioritize unit-level queries,
    and generate an AI answer using Gemini.
    """

    # Enrich follow-up queries if the current question is short or referential
    retrieval_query = question
    if conversation_history:
        last_user_msg = next((m.get("content", "") for m in reversed(conversation_history) if m.get("role") == "user"), "")
        if last_user_msg and (len(question.split()) <= 4 or any(w in question.lower().split() for w in ["it", "its", "they", "this", "these", "that", "them"])):
            retrieval_query = f"{last_user_msg} {question}"

    # Detect unit mentions in question (e.g. "Unit 2", "Module 3")
    unit_match = re.search(r'\b(unit|module|chapter)\s*([0-9ivxlcdm]+)\b', question, re.IGNORECASE)
    requested_unit = None
    if unit_match:
        requested_unit = f"{unit_match.group(1).lower()} {unit_match.group(2).lower()}"

    query_embedding = create_embeddings([retrieval_query])

    # Detect explicit document name mentions in question (e.g. "from Unit 1.pdf", "in UNIT1.pdf")
    doc_match = re.search(r'\b(?:from|in|using|file|pdf)\s+([A-Za-z0-9_\-\s]+\.pdf)\b', question, re.IGNORECASE)
    requested_doc = doc_match.group(1).strip().lower() if doc_match else None

    # Adaptive retrieval depth: fetch more chunks for detailed / mark-based / step-by-step questions
    q_lower = question.lower()
    is_detailed = any(phrase in q_lower for phrase in [
        "in detail", "detailed", "marks", "step by step", "step-by-step",
        "comprehensive", "in-depth", "procedure", "architecture", "explain in full",
        "advantages and disadvantages", "working principle", "components"
    ]) or (q_lower.startswith("explain ") and len(q_lower.split()) > 3)
    chunk_limit = 7 if is_detailed else (3 if q_lower.startswith("define ") else 4)
    search_k = 14 if (requested_unit or requested_doc or is_detailed) else 6

    query_embedding = create_embeddings([retrieval_query])

    # Search top candidates from store
    raw_results = store.search(
        query_embedding,
        top_k=search_k,
        filter_metadata=filter_metadata
    )

    if not raw_results:
        # Fallback without metadata filter if store didn't have metadata (backward compatibility)
        raw_results = store.search(query_embedding, top_k=search_k)

    # Document-level or unit-level filtering & re-ranking
    if requested_doc and raw_results:
        # If student explicitly asked for a specific document, filter to that document
        doc_filtered = [
            item for item in raw_results
            if requested_doc in str(item.get("metadata", {}).get("filename", "")).lower()
        ]
        if doc_filtered:
            raw_results = doc_filtered

    if (requested_doc or requested_unit) and raw_results:
        def rank_key(item):
            text_lower = item.get("text", "").lower()
            meta = item.get("metadata", {})
            meta_unit = str(meta.get("unit", "")).lower()
            meta_file = str(meta.get("filename", "")).lower()

            bonus = 0.0
            if requested_doc and requested_doc in meta_file:
                bonus += 1.0
            if requested_unit and (requested_unit in meta_unit or requested_unit in meta_file):
                bonus += 0.5
            if requested_unit and requested_unit in text_lower:
                bonus += 0.3
            return item.get("score", 0.0) + bonus

        raw_results = sorted(raw_results, key=rank_key, reverse=True)

    # Filter out chunks with negligible similarity (unrelated query / topic not covered)
    # FAISS inner product scores for normalized vectors range [-1, 1], where > 0.35 indicates semantic relevance
    relevant_chunks = [
        item for item in raw_results
        if item.get("score", 0.0) >= 0.30
    ]
    # If no chunk meets relevance threshold, the topic is not covered in the uploaded study material
    results = relevant_chunks[:chunk_limit] if relevant_chunks else []

    # Format context and sources
    context_chunks = []
    source_names = set()
    source_citations = []
    seen_citations = set()

    for res in results:
        meta = res.get("metadata", {})
        fname = meta.get("filename") or res.get("source") or "Study Material"
        page = meta.get("page")
        
        # Valid page string only if page metadata is a positive integer
        has_valid_page = False
        try:
            if page is not None and int(page) > 0:
                has_valid_page = True
        except (ValueError, TypeError):
            has_valid_page = False

        page_str = f" (Page {page})" if has_valid_page else ""
        citation_str = f"{fname}{page_str}"

        source_names.add(fname)
        if citation_str not in seen_citations:
            seen_citations.add(citation_str)
            source_citations.append(citation_str)

        context_chunks.append(f"[{fname}{page_str}]\n{res['text']}")

    context = "\n\n".join(context_chunks)

    # Generate answer with Gemini (or adaptive fallback)
    answer = generate_answer(
        question,
        context,
        conversation_history=conversation_history
    )

    return {
        "question": question,
        "answer": answer,
        "sources": results,
        "source_materials": sorted(list(source_names)),
        "source_citations": source_citations
    }


