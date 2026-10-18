import faiss
import numpy as np


# -----------------------------
# FAISS Vector Store
# -----------------------------

class FAISSStore:

    def __init__(self, dimension):
        """
        Create a FAISS vector store.

        Inner Product is used with normalized vectors,
        which gives cosine similarity.
        """

        self.dimension = dimension

        # FAISS index for cosine similarity
        self.index = faiss.IndexFlatIP(
            dimension
        )

        # Store original text chunks and associated metadata
        self.chunks = []
        self.metadata = []


    # -----------------------------
    # Add Embeddings
    # -----------------------------

    def add_embeddings(
        self,
        embeddings,
        text_chunks,
        metadata_list=None
    ):
        """
        Add embedding vectors, their corresponding text chunks,
        and optional metadata dictionaries.
        """

        embeddings = np.asarray(
            embeddings,
            dtype="float32"
        )

        if embeddings.size == 0:
            return

        # Normalize vectors for cosine similarity
        faiss.normalize_L2(
            embeddings
        )

        # Add vectors to FAISS
        self.index.add(
            embeddings
        )

        # Store corresponding text
        self.chunks.extend(
            text_chunks
        )

        # Store metadata
        if metadata_list is not None:
            self.metadata.extend(metadata_list)
        else:
            self.metadata.extend([{} for _ in text_chunks])


    # -----------------------------
    # Search
    # -----------------------------

    def search(
        self,
        query_embedding,
        top_k=3,
        filter_metadata=None
    ):
        """
        Search for the most relevant text chunks.
        Supports optional metadata filtering:
        filter_metadata: dict of key-value pairs (e.g. {"student_id": 1, "subject": "RM"})
        """

        if self.index.ntotal == 0:
            return []

        query_embedding = np.asarray(
            query_embedding,
            dtype="float32"
        ).reshape(1, -1)

        # Normalize query vector
        faiss.normalize_L2(
            query_embedding
        )

        # If metadata filtering is requested, we retrieve more candidates first to satisfy top_k
        fetch_k = self.index.ntotal if filter_metadata else min(max(top_k * 3, 10), self.index.ntotal)

        scores, indices = self.index.search(
            query_embedding,
            fetch_k
        )

        results = []

        for score, index in zip(
            scores[0],
            indices[0]
        ):
            if index != -1 and index < len(self.chunks):
                meta = self.metadata[index] if index < len(self.metadata) else {}

                # Check metadata match
                if filter_metadata:
                    match = True
                    for k, v in filter_metadata.items():
                        if v is not None and str(meta.get(k, "")).strip().lower() != str(v).strip().lower():
                            match = False
                            break
                    if not match:
                        continue

                res_dict = {
                    "score": float(score),
                    "text": self.chunks[index]
                }
                if meta:
                    res_dict["metadata"] = meta
                    res_dict["source"] = meta.get("filename")
                    res_dict["page"] = meta.get("page")
                    res_dict["unit"] = meta.get("unit")

                results.append(res_dict)

                if len(results) >= top_k:
                    break

        return results