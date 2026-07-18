import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List, Dict
from core.entities import LawRecord
from core.use_cases import VectorStore

class FAISSVectorStore(VectorStore):
    def __init__(self, index_dir: str = "indexes", model_name: str = "all-MiniLM-L6-v2"):
        self.index_dir = index_dir
        self.index_file = os.path.join(index_dir, "faiss.index")
        self.meta_file = os.path.join(index_dir, "meta.pkl")
        self.model = SentenceTransformer(model_name)
        self.index = None
        self.record_ids: List[int] = []

    def build_or_load(self, records: List[LawRecord], rebuild: bool = False):
        """Loads FAISS vector cache or builds it using a list of domain LawRecords."""
        os.makedirs(self.index_dir, exist_ok=True)
        import pickle

        if not rebuild and os.path.exists(self.index_file) and os.path.exists(self.meta_file):
            self.index = faiss.read_index(self.index_file)
            with open(self.meta_file, "rb") as f:
                self.record_ids = pickle.load(f)
        else:
            self.rebuild_index(records)

    def rebuild_index(self, records: List[LawRecord]) -> None:
        import pickle
        self.record_ids = [rec.id for rec in records]
        texts = [rec.to_searchable_string() for rec in records]

        if not texts:
            print("[VectorStore] No records to embed. Index not built.")
            return

        vectors = self.model.encode(texts).astype("float32")
        self.index = faiss.IndexFlatL2(vectors.shape[1])
        self.index.add(vectors)

        faiss.write_index(self.index, self.index_file)
        with open(self.meta_file, "wb") as f:
            pickle.dump(self.record_ids, f)

    def search(self, query: str, k: int) -> List[Dict]:
        if self.index is None or not self.record_ids:
            return []

        q_vec = self.model.encode([query]).astype("float32")
        search_k = min(k, len(self.record_ids))
        if search_k <= 0:
            return []

        distances, indices = self.index.search(q_vec, search_k)
        results = []
        for idx, dist in zip(indices[0], distances[0]):
            item_idx = int(idx)
            if 0 <= item_idx < len(self.record_ids):
                results.append({
                    "record_id": self.record_ids[item_idx],
                    "score": float(dist)
                })
        return results
