"""
semantic.py - SEMANTIC search: find words that MEAN something similar.

A normal search for "delete" only finds documents containing the exact word
"delete".  Semantic search also looks for "remove", "erase", ... because
pre-trained GloVe vectors place words with similar meaning close together.

Our own matching logic (no LLM, no transformer):
    1. every word is a unit-length vector (made by build_embeddings.py)
    2. similarity of two words = dot product of their vectors (= cosine)
    3. for a query word, ONE matrix-vector product gives its similarity to
       every vocabulary word at once;
    4. we keep the best k words above a threshold, never the word itself.

search_engine.py then treats each query word as the group
"the word OR its similar words" (similar words count for less, see ranking.py).
"""
import numpy as np

from build_embeddings import VECTORS_FILE, MIN_DOC_FREQ

SIMILARITY_THRESHOLD = 0.7     # weaker matches are mostly noise (GloVe 50d is not very precise)


class SemanticExpander:
    def __init__(self, lexicon, vectors_path=VECTORS_FILE, threshold=SIMILARITY_THRESHOLD):
        if not vectors_path.exists():
            raise FileNotFoundError(
                f"{vectors_path} not found - run: python src/build_embeddings.py <glove file>")
        data = np.load(vectors_path)
        self.words = [str(w) for w in data["words"]]
        self.matrix = data["vectors"]                          # (num_words, dim), unit length
        self.index = {w: i for i, w in enumerate(self.words)}
        self.threshold = threshold
        # Only suggest words that really occur in our documents.
        self.usable = np.array([lexicon.get(w, [0, 0])[1] >= MIN_DOC_FREQ for w in self.words])

    def expand(self, word, k=3):
        """Return up to k similar words as [(word, similarity), ...], best first."""
        i = self.index.get(word)
        if i is None:
            return []
        sims = self.matrix @ self.matrix[i]                    # similarity to ALL words
        sims[i] = -1.0                                         # never return the word itself
        sims[~self.usable] = -1.0
        best = np.argsort(sims)[::-1][:k]
        return [(self.words[j], float(sims[j])) for j in best if sims[j] >= self.threshold]
