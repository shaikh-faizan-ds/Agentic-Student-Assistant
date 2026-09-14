import faiss
import numpy as np


class FAISSStore:

    def __init__(self, dimension):
        self.dimension = dimension

        # FAISS index for cosine similarity
        self.index = faiss.IndexFlatIP(dimension)

        # Keep the original text chunks
        self.chunks = []

    def add_embeddings(self, embeddings, text_chunks):

        # Convert to float32
        embeddings = np.asarray(
            embeddings,
            dtype="float32"
        )

        # Normalize vectors for cosine similarity
        faiss.normalize_L2(embeddings)

        # Add vectors to FAISS
        self.index.add(embeddings)

        # Store corresponding text
        self.chunks.extend(text_chunks)

    def search(self, query_embedding, top_k=3):

        query_embedding = np.asarray(
            query_embedding,
            dtype="float32"
        ).reshape(1, -1)

        # Normalize query vector
        faiss.normalize_L2(query_embedding)

        scores, indices = self.index.search(
            query_embedding,
            top_k
        )

        results = []

        for score, index in zip(scores[0], indices[0]):

            if index != -1:
                results.append({
                    "score": float(score),
                    "text": self.chunks[index]
                })

        return results