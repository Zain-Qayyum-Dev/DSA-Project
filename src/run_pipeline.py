"""
run_pipeline.py - runs every indexing step in order and prints timings.

Usage:
    python src/run_pipeline.py                                  # full data/docs.jsonl
    python src/run_pipeline.py data/sample/docs_sample.jsonl    # sample
"""
from build_barrels import build_barrels
import sys
import time

import config
from build_lexicon import build_lexicon
from build_forward_index import build_forward_index
from build_inverted_index import build_inverted_index


def run_pipeline(docs_path):
    total = time.time()

    t = time.time()
    n_docs, lexicon, _ = build_lexicon(docs_path, config.LEXICON_FILE)
    print(f"[1/4] Lexicon        : {len(lexicon)} words, {n_docs} docs  ({time.time() - t:.1f}s)")

    t = time.time()
    n = build_forward_index(docs_path, lexicon,
                            config.FORWARD_INDEX_FILE, config.DOC_META_FILE)
    print(f"[2/4] Forward index  : {n} docs  ({time.time() - t:.1f}s)")

    t = time.time()
    w = build_inverted_index(config.FORWARD_INDEX_FILE,
                             config.INVERTED_INDEX_FILE, len(lexicon))
    print(f"[3/4] Inverted index : {w} words  ({time.time() - t:.1f}s)")

    t = time.time()
    m = build_barrels()
    print(f"[4/4] Barrels        : {m['num_barrels']} barrels, "
          f"{m['total_words']} words, {m['total_postings']} postings  "
          f"({time.time() - t:.1f}s)")

    print(f"Done in {time.time() - total:.1f}s -> {config.INDEX_DIR}")


if __name__ == "__main__":
    docs_path = sys.argv[1] if len(sys.argv) > 1 else config.DOCS_FILE
    run_pipeline(docs_path)