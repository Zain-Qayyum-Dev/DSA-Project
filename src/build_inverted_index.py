"""
Inverted index builder.

Flips the forward index (doc -> words) into word -> documents.
To keep RAM low we work in word-id RANGES: each pass collects postings only
for ids in [low, high), writes them sorted by word_id, then frees memory.
Docs may not be stored in doc_id order, so each postings list is sorted by
doc_id before it is written.
"""
import json
import os
import sys
import time

import config
from text_utils import read_jsonl

RANGE_SIZE = 50000


def build_inverted_index(fwd_path, out_path, vocab_size, range_size=RANGE_SIZE):
    os.makedirs(os.path.dirname(str(out_path)) or ".", exist_ok=True)
    words_written = 0
    with open(out_path, "w", encoding="utf-8") as out:
        for low in range(0, vocab_size, range_size):
            high = min(low + range_size, vocab_size)
            postings = {}                      # word_id -> list of postings
            for doc in read_jsonl(fwd_path):   # one full pass per range
                doc_id = doc["doc_id"]
                for wid_str, (title_tf, tag_tf, body_tf, pos) in doc["terms"].items():
                    wid = int(wid_str)
                    if low <= wid < high:
                        postings.setdefault(wid, []).append(
                            [doc_id, title_tf, tag_tf, body_tf, pos])
            for wid in sorted(postings):
                postings[wid].sort()           # sort by doc_id (first item)
                out.write(json.dumps({
                    "word_id": wid,
                    "df": len(postings[wid]),
                    "postings": postings[wid],
                }) + "\n")
                words_written += 1
    return words_written


if __name__ == "__main__":
    from build_lexicon import load_lexicon

    start = time.time()
    vocab_size = len(load_lexicon())
    n = build_inverted_index(config.FORWARD_INDEX_FILE,
                             config.INVERTED_INDEX_FILE, vocab_size)
    print(f"Words written : {n}")
    print(f"Time          : {time.time() - start:.1f}s")