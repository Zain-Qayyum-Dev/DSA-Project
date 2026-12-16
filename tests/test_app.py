"""Tests for the Flask routes in app.py (fake plug-ins, no files needed)."""
import json
import time

import helpers  # noqa: F401
from helpers import FakeReader, FakeSemantic, build_index

from app import create_app, clean_document
from search_engine import SearchEngine


class FakeAutocomplete:
    WORDS = ["install", "installed", "installation", "java", "javascript"]

    def suggest(self, prefix, k=5):
        return [w for w in self.WORDS if w.startswith(prefix)][:k]


class FakeDynamicStore:
    """Mimics DynamicIndex enough for the routes: add_document + search hooks."""
    def __init__(self):
        self.docs, self.next_id = {}, 1000

    @property
    def num_docs(self):
        return len(self.docs)

    def add_document(self, doc):
        self.next_id += 1
        self.docs[self.next_id] = doc
        return self.next_id

    def postings(self, word):
        return []

    def meta(self, doc_id):
        return None


def fake_parse(filename, raw):
    if filename.endswith(".bad"):
        raise ValueError("cannot read this file")
    return json.loads(raw)


def make_client(with_plugins=True):
    lexicon, postings, meta = build_index()
    dyn = FakeDynamicStore() if with_plugins else None
    engine = SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta,
                          semantic=FakeSemantic() if with_plugins else None, dynamic=dyn)
    app = create_app(engine=engine, autocomplete=FakeAutocomplete() if with_plugins else None,
                     dynamic=dyn, parse_upload=fake_parse if with_plugins else None)
    return app.test_client(), dyn


def test_pages_load():
    client, _ = make_client()
    assert b"TechSeek" in client.get("/").data
    assert b"Add content" in client.get("/add").data
    assert client.get("/health").data == b"ok"


def test_search_api_returns_results_and_paging_info():
    client, _ = make_client()
    data = client.get("/api/search?q=install&page=1").get_json()
    assert data["total"] == 3 and data["page"] == 1 and len(data["results"]) == 3
    assert {"title", "snippet", "tags", "votes", "answers", "relevance"} <= set(data["results"][0])


def test_search_api_survives_bad_input():
    client, _ = make_client()
    assert client.get("/api/search?q=install&page=abc").status_code == 200
    assert client.get("/api/search?q=install&page=-4").get_json()["page"] == 1
    assert client.get("/api/search").get_json()["total"] == 0
    assert client.get("/api/search?q=" + "x" * 5000).status_code == 200


def test_semantic_flag():
    client, _ = make_client()
    assert client.get("/api/search?q=erase+folder").get_json()["total"] == 0
    assert client.get("/api/search?q=erase+folder&semantic=1").get_json()["total"] == 1


def test_suggest_completes_last_word_and_keeps_the_rest():
    client, _ = make_client()
    assert client.get("/api/suggest?q=ins").get_json()["suggestions"] == [
        "install", "installed", "installation"]
    assert client.get("/api/suggest?q=how+to+ja").get_json()["suggestions"] == [
        "how to java", "how to javascript"]
    assert client.get("/api/suggest?q=").get_json()["suggestions"] == []
    assert client.get("/api/suggest?q=install+").get_json()["suggestions"] == []


def test_suggest_without_plugin_is_empty_not_an_error():
    client, _ = make_client(with_plugins=False)
    assert client.get("/api/suggest?q=ins").get_json()["suggestions"] == []


def test_add_document_then_validation_errors():
    client, dyn = make_client()
    ok = client.post("/api/add", json={"title": "My title", "tags": "a, b",
                                       "question": "text", "answers": ["x"]})
    assert ok.status_code == 200 and ok.get_json()["doc_id"] == 1001
    assert dyn.docs[1001]["tags"] == ["a", "b"]
    assert client.post("/api/add", json={"title": "", "question": "x"}).status_code == 400
    assert client.post("/api/add", json={"title": "t"}).status_code == 400
    assert client.post("/api/add", data="not json").status_code == 400


def test_add_without_plugin_gives_503():
    client, _ = make_client(with_plugins=False)
    assert client.post("/api/add", json={"title": "t", "question": "q"}).status_code == 503
    assert client.post("/api/upload").status_code == 503


def test_upload_runs_as_background_job():
    client, dyn = make_client()
    docs = [{"title": f"t{i}", "question": "q"} for i in range(3)] + [{"title": "", "question": "q"}]
    raw = json.dumps(docs).encode()
    resp = client.post("/api/upload", data={"file": (__import__("io").BytesIO(raw), "docs.json")},
                       content_type="multipart/form-data")
    assert resp.status_code == 202
    job_id = resp.get_json()["job_id"]
    for _ in range(50):
        job = client.get(f"/api/jobs/{job_id}").get_json()
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "done" and job["added"] == 3 and job["total"] == 4   # bad one skipped
    assert len(dyn.docs) == 3


def test_upload_failure_is_reported():
    client, _ = make_client()
    resp = client.post("/api/upload", data={"file": (__import__("io").BytesIO(b"x"), "a.bad")},
                       content_type="multipart/form-data")
    job_id = resp.get_json()["job_id"]
    for _ in range(50):
        job = client.get(f"/api/jobs/{job_id}").get_json()
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "failed" and "cannot read" in job["error"]
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.post("/api/upload", data={}, content_type="multipart/form-data").status_code == 400


def test_stats():
    client, _ = make_client()
    stats = client.get("/api/stats").get_json()
    assert stats["documents"] == 4 and stats["vocabulary"] > 10
    assert stats["features"] == {"autocomplete": True, "semantic": True, "add": True, "upload": True}


def test_clean_document_normalises_fields():
    doc, err = clean_document({"title": " T ", "body": "Q", "tags": "Java, Install", "answers": "A"})
    assert err is None and doc["title"] == "T" and doc["tags"] == ["java", "install"]
    assert doc["answers"] == ["A"] and doc["question"] == "Q"
    assert clean_document([1, 2])[1] is not None


# ---------------------------------------------------------------- document page
class FakeStore:
    def __init__(self):
        self.docs = {1: {"doc_id": 1, "title": "x", "question": "How do I <b>install</b> it?",
                         "answers": ["Use apt.", "Or snap."]}}

    def get(self, doc_id):
        return self.docs.get(doc_id)


def make_client_with_store():
    lexicon, postings, meta = build_index()
    engine = SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta)
    return create_app(engine=engine, store=FakeStore()).test_client(), meta


def test_doc_page_shows_question_and_answers_and_escapes_html():
    client, meta = make_client_with_store()
    resp = client.get("/doc/1?q=install")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Use apt." in html and "Or snap." in html
    assert "&lt;b&gt;install&lt;/b&gt;" in html          # text, never live HTML
    assert "<b>install</b>" not in html


def test_api_doc_returns_json():
    client, meta = make_client_with_store()
    data = client.get("/api/doc/1").get_json()
    assert data["full_text"] is True and data["answers"] == ["Use apt.", "Or snap."]


def test_doc_page_without_store_falls_back_to_snippet():
    client, _ = make_client(with_plugins=False)
    doc_id = next(iter(client.get("/api/search?q=install").get_json()["results"]))["doc_id"]
    data = client.get(f"/api/doc/{doc_id}").get_json()
    assert data["full_text"] is False and data["question"]


def test_unknown_document_is_404():
    client, _ = make_client(with_plugins=False)
    assert client.get("/doc/987654").status_code == 404
    assert client.get("/api/doc/987654").status_code == 404


def test_results_and_detail_page_link_to_the_original_question():
    client, meta = make_client_with_store()
    results = client.get("/api/search?q=install").get_json()["results"]
    assert results and all(r["url"] == "https://askubuntu.com/questions/%d" % r["doc_id"] for r in results)
    html = client.get("/doc/1").get_data(as_text=True)
    assert 'href="https://askubuntu.com/questions/1"' in html and "View the original on Ask Ubuntu" in html


def test_added_documents_have_no_askubuntu_link(tmp_path):
    from dynamic_index import DynamicIndex
    lexicon, postings, meta = build_index()
    dyn = DynamicIndex(first_doc_id=max(meta) + 1, persist_path=tmp_path / "added.jsonl")
    engine = SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta, dynamic=dyn)
    client = create_app(engine=engine, dynamic=dyn).test_client()
    new_id = dyn.add_document({"title": "Zzzfoo", "tags": [], "question": "zzzfoo bar", "answers": ["a"]})
    res = client.get("/api/search?q=zzzfoo").get_json()["results"]
    assert res and res[0]["doc_id"] == new_id and res[0]["url"] is None
    page = client.get("/api/doc/%d" % new_id).get_json()
    assert page["url"] is None and page["full_text"] is True and page["answers"] == ["a"]
