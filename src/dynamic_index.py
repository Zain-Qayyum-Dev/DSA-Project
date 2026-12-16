"""
dynamic_index.py - documents added AFTER the big index was built.

The barrels are read-only files built in one batch.  Rebuilding them for every
new document would take minutes, so new documents go into a small EXTRA index
that lives in memory and is searched together with the barrels:

    query "java"  ->  postings from the barrels  +  postings from this object

Each new document is split into words with the SAME tokenizer as the big index
(text_utils.doc_fields) and stored in the SAME 5-number posting format:
    [doc_id, title_tf, tag_tf, body_tf, first_body_pos]
so ranking.py scores old and new documents in exactly the same way.

A new document is searchable the moment add_document() returns (milliseconds,
far below the one-minute limit) and searching is never blocked for long,
because a lock is held only for the few microseconds of the actual update.

Added documents are also appended to data/added_docs.jsonl and read back when
the server starts, so they survive a restart.
"""
import json
import threading
from collections import Counter
from datetime import date

import config
from text_utils import doc_fields, read_jsonl

PERSIST_FILE = config.DATA_DIR / "added_docs.jsonl"
SNIPPET_CHARS = 150


class DynamicIndex:
    def __init__(self, first_doc_id, persist_path=PERSIST_FILE):
        self._next_id = first_doc_id
        self._postings = {}        # word -> list of postings
        self._meta = {}            # doc_id -> metadata dict
        self._docs = {}            # doc_id -> the full document (for the detail page)
        self._lock = threading.Lock()
        self._persist_path = persist_path
        if persist_path is not None and persist_path.exists():
            for doc in read_jsonl(persist_path):       # same order -> same ids as before
                self._add(doc)

    @property
    def num_docs(self):
        return len(self._meta)

    # ------------------------------------------------------------------
    def add_document(self, doc):
        """Index one document (dict with title, tags, question, answers).
        Returns its new doc_id."""
        return self._add(doc, persist=True)

    def _add(self, doc, persist=False):
        title, tags, body = doc_fields(doc)
        title_tf, tag_tf, body_tf = Counter(title), Counter(tags), Counter(body)
        first_pos = {}
        for position, word in enumerate(body):
            first_pos.setdefault(word, position)          # first appearance only

        answers = doc.get("answers", [])
        meta = {
            "title": doc.get("title", ""),
            "tags": list(doc.get("tags", [])),
            "score": 0, "views": 0,
            "answer_count": len(answers),
            "created": date.today().isoformat(),
            "snippet": doc.get("question", "")[:SNIPPET_CHARS],
        }
        with self._lock:                                  # short: only the update itself
            doc_id = self._next_id
            self._next_id += 1
            meta["doc_id"] = doc_id
            self._meta[doc_id] = meta
            self._docs[doc_id] = doc
            for word in set(title) | set(tags) | set(body):
                self._postings.setdefault(word, []).append(
                    [doc_id, title_tf[word], tag_tf[word], body_tf[word], first_pos.get(word, -1)])
            if persist and self._persist_path is not None:
                # written under the same lock as the id, so the file order = id order
                self._persist_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self._persist_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(doc, ensure_ascii=False) + "\n")
        return doc_id

    # ------------------------------------------------------------------
    def postings(self, word):
        """Postings of `word` in the added documents ([] if none)."""
        with self._lock:
            return list(self._postings.get(word, ()))

    def get_document(self, doc_id):
        with self._lock:
            return self._docs.get(doc_id)

    def meta(self, doc_id):
        with self._lock:
            return self._meta.get(doc_id)
