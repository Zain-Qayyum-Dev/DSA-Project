"""Tests for dynamic_index.py and ingest.py (adding documents later)."""
import json
import threading

import helpers  # noqa: F401
from helpers import FakeReader, build_index

from dynamic_index import DynamicIndex
from ingest import parse_upload
from search_engine import SearchEngine

import pytest

DOC = {"title": "Install Rust toolchain", "tags": ["rust"],
       "question": "How do I install rust on Ubuntu with rustup?", "answers": ["Use rustup."]}


def test_added_document_gets_ids_in_order_and_metadata():
    dyn = DynamicIndex(first_doc_id=500, persist_path=None)
    assert dyn.add_document(DOC) == 500
    assert dyn.add_document(DOC) == 501
    assert dyn.num_docs == 2
    meta = dyn.meta(500)
    assert meta["title"] == "Install Rust toolchain" and meta["answer_count"] == 1
    assert meta["doc_id"] == 500 and meta["snippet"].startswith("How do I install")
    assert dyn.meta(9999) is None


def test_postings_use_the_same_five_number_format_as_the_barrels():
    dyn = DynamicIndex(first_doc_id=0, persist_path=None)
    dyn.add_document(DOC)
    # "rust": title once, tag once, body once; body is "how do i install rust ..." -> position 4
    assert dyn.postings("rust") == [[0, 1, 1, 1, 4]]
    assert dyn.postings("toolchain") == [[0, 1, 0, 0, -1]]
    assert dyn.postings("nothere") == []


def test_engine_finds_new_documents_together_with_old_ones():
    lexicon, postings, meta = build_index()
    dyn = DynamicIndex(first_doc_id=max(meta) + 1, persist_path=None)
    engine = SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta, dynamic=dyn)
    assert engine.search("rust")["total"] == 0           # word does not exist yet
    new_id = dyn.add_document(DOC)
    res = engine.search("install rust")                  # 'rust' is NOT in the lexicon at all
    assert [r["doc_id"] for r in res["results"]] == [new_id]
    ids = [r["doc_id"] for r in engine.search("install")["results"]]
    assert new_id in ids and 0 in ids                    # new and old together


def test_documents_survive_a_restart(tmp_path):
    path = tmp_path / "added.jsonl"
    first = DynamicIndex(first_doc_id=10, persist_path=path)
    first.add_document(DOC)
    first.add_document({"title": "Second", "question": "text", "tags": [], "answers": []})
    second = DynamicIndex(first_doc_id=10, persist_path=path)     # "restart"
    assert second.num_docs == 2
    assert second.meta(11)["title"] == "Second"
    assert second.add_document(DOC) == 12


def test_adding_while_searching_from_other_threads_is_safe():
    dyn = DynamicIndex(first_doc_id=0, persist_path=None)
    errors = []

    def writer():
        for _ in range(200):
            dyn.add_document(DOC)

    def reader():
        try:
            for _ in range(400):
                dyn.postings("install")
                dyn.meta(0)
        except Exception as exc:          # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=writer) for _ in range(3)] + \
              [threading.Thread(target=reader) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert dyn.num_docs == 600
    assert len({p[0] for p in dyn.postings("install")}) == 600     # every id unique


# ---------------------------------------------------------------- ingest.py
def test_parse_json_list_single_object_and_jsonl():
    docs = [{"title": "a", "question": "b"}, {"title": "c", "question": "d"}]
    assert parse_upload("x.json", json.dumps(docs).encode()) == docs
    assert parse_upload("x.json", json.dumps(docs[0]).encode()) == [docs[0]]
    jsonl = "\n".join(json.dumps(d) for d in docs) + "\n\n"
    assert parse_upload("X.JSONL", jsonl.encode()) == docs


def test_parse_text_file():
    doc, = parse_upload("note.txt", b"My title\n\nFirst line.\nSecond line.\n")
    assert doc["title"] == "My title" and doc["question"] == "First line. Second line."


@pytest.mark.parametrize("name,raw,message", [
    ("a.json", b"", "empty"),
    ("a.json", b"{not json", "Invalid JSON"),
    ("a.jsonl", b'{"title": "x"}\nnope\n', "Line 2"),
    ("a.txt", b"only a title", "title"),
    ("a.pdf", b"data", "Unsupported"),
    ("a.json", b"[1, 2]", "not a JSON object"),
])
def test_bad_uploads_raise_clear_value_errors(name, raw, message):
    with pytest.raises(ValueError, match=message):
        parse_upload(name, raw)


def test_utf8_bom_and_bad_bytes_are_tolerated():
    raw = b"\xef\xbb\xbf" + json.dumps({"title": "café", "question": "q"}).encode("utf-8")
    assert parse_upload("a.json", raw)[0]["title"] == "café"
    assert parse_upload("a.txt", b"Title\nbad byte \xff here")[0]["question"].startswith("bad byte")


def test_added_document_can_be_read_back_in_full(tmp_path):
    from dynamic_index import DynamicIndex
    idx = DynamicIndex(first_doc_id=50, persist_path=tmp_path / "added.jsonl")
    doc = {"title": "Rust", "tags": ["rust"], "question": "How to install rust?", "answers": ["rustup"]}
    doc_id = idx.add_document(doc)
    assert idx.get_document(doc_id) == doc and idx.get_document(999) is None
