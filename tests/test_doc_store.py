"""Tests for doc_store.py: find one document in a .jsonl file by id."""
import json

import helpers  # noqa: F401
from doc_store import DocStore


def write(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_finds_documents_by_doc_id(tmp_path):
    f = tmp_path / "docs.jsonl"
    write(f, [json.dumps({"doc_id": 5, "title": "a", "question": "q5", "answers": []}),
              json.dumps({"doc_id": 9, "title": "b", "question": "q9 é", "answers": ["x"]})])
    store = DocStore(f)
    assert len(store) == 2
    assert store.get(9)["question"] == "q9 é" and store.get(5)["title"] == "a"
    assert store.get(7) is None


def test_line_number_is_the_id_when_there_is_no_doc_id(tmp_path):
    f = tmp_path / "docs.jsonl"
    write(f, [json.dumps({"title": "first"}), json.dumps({"title": "second"})])
    store = DocStore(f)
    assert store.get(0)["title"] == "first" and store.get(1)["title"] == "second"


def test_text_that_mentions_doc_id_does_not_confuse_it(tmp_path):
    f = tmp_path / "docs.jsonl"
    write(f, [json.dumps({"title": "t", "question": 'the key "doc_id": 77 is here'})])
    assert DocStore(f).get(0)["title"] == "t"


def test_real_file_layout_id_is_the_ask_ubuntu_post_number(tmp_path):
    """Real docs.jsonl: lines start with "id" (a string or a number), ids are NOT 0,1,2..."""
    f = tmp_path / "docs.jsonl"
    write(f, [json.dumps({"id": "1527", "title": "Where do I find system sounds?", "question": "q1"}),
              json.dumps({"id": 2064, "title": "LTS upgrades", "question": "q2"}),
              json.dumps({"id": "2938", "title": "bookmarks", "question": "q3"})])
    store = DocStore(f)
    assert store.get(1527)["title"] == "Where do I find system sounds?"
    assert store.get(2064)["question"] == "q2" and store.get(2938)["title"] == "bookmarks"
    assert store.get(0) is None and store.get(1) is None       # NOT line numbers
