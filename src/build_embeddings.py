"""
build_embeddings.py - shrink a big pre-trained GloVe file to OUR vocabulary.

GloVe gives every English word a list of numbers (a "vector"); words with
similar meaning get similar vectors.  The raw file has 400,000 words and is
170 MB.  We only need the words that exist in our lexicon, so we keep those
and save them as one small numpy file.  The search engine then loads a few
tens of MB instead of the whole GloVe file.

Download (66 MB, GloVe 50-dimensional, from Wikipedia + Gigaword):
  https://github.com/RaRe-Technologies/gensim-data/releases/download/glove-wiki-gigaword-50/glove-wiki-gigaword-50.gz

Usage (after the lexicon exists):
    python src/build_embeddings.py glove-wiki-gigaword-50.gz

Output: data/embeddings/vectors.npz   (words + unit-length vectors)
"""
import gzip
import sys
import time

import numpy as np

import config
from build_lexicon import load_lexicon

MIN_DOC_FREQ = 2     # ignore words that appear in only one document
VECTORS_FILE = config.DATA_DIR / "embeddings" / "vectors.npz"


def open_text(path):
    """Open a .gz or plain-text file for reading."""
    path = str(path)
    if path.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, encoding="utf-8")


def build_embeddings(glove_path, lexicon, out_path=VECTORS_FILE, min_doc_freq=MIN_DOC_FREQ):
    wanted = {w for w, entry in lexicon.items() if entry[1] >= min_doc_freq}
    words, rows = [], []
    with open_text(glove_path) as f:
        for line in f:
            parts = line.rstrip().split(" ")
            if len(parts) < 3:               # the "400000 50" header line
                continue
            if parts[0] in wanted:
                words.append(parts[0])
                rows.append(np.asarray(parts[1:], dtype=np.float32))
    vectors = np.vstack(rows)
    # Make every vector length 1: then cosine similarity is just a dot product.
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out_path, words=np.array(words), vectors=vectors)
    return len(words), len(wanted), vectors.shape[1]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python src/build_embeddings.py <glove file .gz or .txt>")
    start = time.time()
    kept, wanted, dim = build_embeddings(sys.argv[1], load_lexicon())
    print(f"Lexicon words with doc_freq >= {MIN_DOC_FREQ} : {wanted}")
    print(f"Found in GloVe and kept                 : {kept}  ({dim} numbers each)")
    print(f"Saved to                                : {VECTORS_FILE}")
    print(f"Time                                    : {time.time() - start:.1f}s")
