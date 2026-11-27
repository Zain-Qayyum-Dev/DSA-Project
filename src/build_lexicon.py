"""
build_lexicon.py - Step 1 of indexing: build the LEXICON.

The lexicon lists every distinct word in the dataset and gives each one a
unique number (word_id).  Other indexes store these small numbers instead of
long strings, which saves space and makes lookups fast.

For each word we also store
    doc_freq   = in how many documents it appears (used later for ranking)
    total_freq = how many times it appears overall

Words are sorted ALPHABETICALLY before ids are assigned, so ids follow
alphabetical order.  That makes the lexicon easy to search and lets the
barrels (next deliverable) be simple ranges of word ids.

Output: index/lexicon.json     {"word": [word_id, doc_freq, total_freq], ...}

Usage:
    python src/build_lexicon.py                        # full data/docs.jsonl
    python src/build_lexicon.py data/sample/docs_mini.jsonl
"""
import json
import sys
import time
from collections import Counter

import config
from text_utils import doc_fields, read_jsonl


def build_lexicon(docs_path, out_path):
    doc_freq = Counter()     # word -> number of documents containing it
    total_freq = Counter()   # word -> total occurrences
    n_docs = 0

    # PASS over the data: stream documents one at a time.
    for doc in read_jsonl(docs_path):
        n_docs += 1
        title, tags, body = doc_fields(doc)
        tokens = title + tags + body
        total_freq.update(tokens)       # counts every occurrence
        doc_freq.update(set(tokens))    # set() => count each doc only once

    # Sort the vocabulary and number it 0, 1, 2, ...
    lexicon = {}
    for word_id, word in enumerate(sorted(total_freq)):
        lexicon[word] = [word_id, doc_freq[word], total_freq[word]]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, ensure_ascii=False, separators=(",", ":"))
    return n_docs, lexicon, total_freq


def load_lexicon(path=config.LEXICON_FILE):
    """Load lexicon.json back as a dict (used by the forward/inverted index)."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    docs_path = sys.argv[1] if len(sys.argv) > 1 else config.DOCS_FILE
    out_path = config.LEXICON_FILE
    start = time.time()
    n_docs, lexicon, total_freq = build_lexicon(docs_path, out_path)
    print(f"Documents read    : {n_docs}")
    print(f"Vocabulary size   : {len(lexicon)} distinct words")
    print(f"Most common words : {[w for w, _ in total_freq.most_common(10)]}")
    print(f"Saved to          : {out_path}")
    print(f"Time              : {time.time() - start:.1f}s")
