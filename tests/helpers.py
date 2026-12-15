"""Tiny in-memory index + fake plug-ins, so search tests need no files on disk."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from text_utils import doc_fields  # noqa: E402

DOCS = [
    {"doc_id": 0, "title": "How to install Java on Ubuntu", "tags": ["java", "install"],
     "question": "I want to install java on my machine. Which package?",
     "answers": ["Use apt install default-jdk to get java."], "score": 40, "views": 9000, "answer_count": 3},
    {"doc_id": 1, "title": "Wifi not working after update", "tags": ["wifi", "drivers"],
     "question": "After the update my wifi stopped. I tried to install a driver.",
     "answers": ["Reinstall the broadcom driver."], "score": 5, "views": 800, "answer_count": 1},
    {"doc_id": 2, "title": "Remove a folder from the terminal", "tags": ["command-line"],
     "question": "How do I delete a directory? I know java is installed already.",
     "answers": ["Use rm -r folder."], "score": 12, "views": 3000, "answer_count": 2},
    {"doc_id": 3, "title": "Install Python packages", "tags": ["python", "pip"],
     "question": "How can I install packages with pip on ubuntu?",
     "answers": ["Use pip install name."], "score": 8, "views": 1200, "answer_count": 1},
]


def build_index(docs=DOCS):
    """Return (lexicon, postings_by_word_id, doc_meta) for a list of docs."""
    per_word = {}
    doc_freq, total_freq = Counter(), Counter()
    for doc in docs:
        title, tags, body = doc_fields(doc)
        words = set(title + tags + body)
        doc_freq.update(words)
        total_freq.update(title + tags + body)
        for w in words:
            first = body.index(w) if w in body else -1
            per_word.setdefault(w, []).append(
                [doc["doc_id"], title.count(w), tags.count(w), body.count(w), first])
    lexicon, postings = {}, {}
    for wid, w in enumerate(sorted(total_freq)):
        lexicon[w] = [wid, doc_freq[w], total_freq[w]]
        postings[wid] = sorted(per_word[w])
    meta = {d["doc_id"]: {"doc_id": d["doc_id"], "title": d["title"], "tags": d["tags"],
                          "score": d["score"], "views": d["views"],
                          "answer_count": d["answer_count"], "created": "2020-01-01",
                          "snippet": d["question"][:80]} for d in docs}
    return lexicon, postings, meta


class FakeReader:
    """Same call as BarrelReader.get_postings, but reads a dict."""
    def __init__(self, postings):
        self.postings = postings

    def get_postings(self, word_id):
        return self.postings.get(word_id, [])


class FakeSemantic:
    def expand(self, word, k=3):
        table = {"erase": [("delete", 0.8)], "remove": [("delete", 0.6)], "folder": [("directory", 0.7)]}
        return table.get(word, [])[:k]


class FakeDynamic:
    """Holds one extra document, indexed by word string."""
    def __init__(self):
        self.docs = {100: {"doc_id": 100, "title": "Install Rust toolchain", "tags": ["rust"],
                           "score": 0, "views": 0, "answer_count": 0, "created": "2026-12-14",
                           "snippet": "rustup"}}
        self.num_docs = 1

    def postings(self, word):
        return {"install": [[100, 1, 0, 0, -1]], "rust": [[100, 1, 1, 0, -1]],
                "toolchain": [[100, 1, 0, 0, -1]]}.get(word, [])

    def meta(self, doc_id):
        return self.docs.get(doc_id)
