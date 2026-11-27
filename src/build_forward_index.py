"""
Forward index builder.

A forward index maps each DOCUMENT to the words it contains. For every
document we store how often each word appears in the title, the tags and
the body, plus where it first appears in the body. The inverted index
(built by C) is made by flipping this: word -> list of documents.
"""
import json
import os

import config
from text_utils import doc_fields, read_jsonl


def build_forward_index(docs_path, lexicon, fwd_path, meta_path):
    os.makedirs(os.path.dirname(fwd_path) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(meta_path) or ".", exist_ok=True)

    count = 0
    with open(fwd_path, "w", encoding="utf-8") as fwd, \
         open(meta_path, "w", encoding="utf-8") as meta:
        for doc in read_jsonl(docs_path):
            title_toks, tag_toks, body_toks = doc_fields(doc)

            terms = {}
            fields = ((0, title_toks), (1, tag_toks), (2, body_toks))
            for field_idx, toks in fields:
                for pos, tok in enumerate(toks):
                    if tok not in lexicon:
                        continue
                    wid = str(lexicon[tok][0])
                    entry = terms.setdefault(wid, [0, 0, 0, -1])
                    entry[field_idx] += 1
                    if field_idx == 2 and entry[3] == -1:
                        entry[3] = pos
            length = len(title_toks) + len(tag_toks) + len(body_toks)
            fwd.write(json.dumps(
                {"doc_id": doc["id"], "length": length, "terms": terms},
                ensure_ascii=False) + "\n")
            meta.write(json.dumps({
                "doc_id": doc["id"],
                "title": doc["title"],
                "tags": doc["tags"],
                "score": doc["score"],
                "views": doc["views"],
                "answer_count": doc["answer_count"],
                "created": doc["created"],
                "snippet": doc["question"][:200],
            }, ensure_ascii=False) + "\n")
            count += 1
    return count
if __name__ == "__main__":
    import sys
    from build_lexicon import load_lexicon

    docs_path = sys.argv[1] if len(sys.argv) > 1 else config.DOCS_FILE
    lexicon = load_lexicon()
    n = build_forward_index(docs_path, lexicon,
                            "index/forward_index.jsonl",
                            "index/doc_meta.jsonl")
    print(f"Indexed {n} documents")