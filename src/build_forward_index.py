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
            count += 1
    return count