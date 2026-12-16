"""
doc_store.py - fetch the FULL text of one document (question + answers).

The search index only keeps a short snippet. When a user clicks a result we
need the whole document, so we read it straight from data/docs.jsonl.

In the real file each line starts with "id" = the Ask Ubuntu question number
(the same number the index uses as doc_id); test files may use "doc_id".

At start-up we scan the file ONCE and remember where every line begins
(doc_id -> byte position). A lookup is then one seek + one readline, and the
file itself is never loaded into RAM (only ~97,000 small numbers are).
"""
import json
import re

import config

_ID_AT_START = re.compile(rb'^\{\s*"(?:doc_id|id)"\s*:\s*"?(\d+)"?')


class DocStore:
    def __init__(self, path=config.DOCS_FILE):
        self.path = path
        self._offset = {}
        with open(path, "rb") as f:
            position = 0
            for line_no, line in enumerate(f):
                if line.strip():
                    m = _ID_AT_START.match(line)
                    # no id key at the start of the line: line number = id
                    doc_id = int(m.group(1)) if m else line_no
                    self._offset[doc_id] = position
                position += len(line)

    def __len__(self):
        return len(self._offset)

    def get(self, doc_id):
        """Return the document dict, or None if this id is not in the file."""
        pos = self._offset.get(doc_id)
        if pos is None:
            return None
        with open(self.path, "rb") as f:
            f.seek(pos)
            return json.loads(f.readline().decode("utf-8"))


def load_doc_store():
    """DocStore if data/docs.jsonl exists on this machine, else None."""
    try:
        return DocStore()
    except OSError:
        return None
