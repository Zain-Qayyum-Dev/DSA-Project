"""Tests for search_engine.py and ranking.py (run: python -m pytest tests -v)."""
import helpers  # noqa: F401  (also puts src/ on sys.path)
from helpers import FakeDynamic, FakeReader, FakeSemantic, build_index

import ranking
from search_engine import SearchEngine


def make_engine(**kw):
    lexicon, postings, meta = build_index()
    return SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta, **kw)


def ids(result):
    return [r["doc_id"] for r in result["results"]]


def test_single_word_finds_every_document_containing_it():
    res = make_engine().search("java")
    assert set(ids(res)) == {0, 2}
    assert res["total"] == 2


def test_title_and_tag_match_ranks_above_body_only_match():
    # doc 0 has "java" in title + tags; doc 2 only in the body
    assert ids(make_engine().search("java"))[0] == 0


def test_multi_word_is_and_search():
    res = make_engine().search("install java")
    assert ids(res) == [0]             # doc 3 has install but not java


def test_word_missing_from_lexicon_gives_no_results():
    res = make_engine().search("install zzzznotaword")
    assert res["total"] == 0 and res["results"] == []


def test_empty_and_symbol_only_queries_are_safe():
    for q in ["", "   ", "!!! ???"]:
        res = make_engine().search(q)
        assert res["total"] == 0


def test_query_is_case_insensitive_and_ignores_duplicates():
    a = make_engine().search("JAVA java Java")
    assert ids(a) == ids(make_engine().search("java"))
    assert a["terms"] == ["java"]


def test_pagination():
    engine = make_engine()
    p1 = engine.search("install", page=1, per_page=2)
    p2 = engine.search("install", page=2, per_page=2)
    assert p1["total"] == 3 and p1["pages"] == 2
    assert len(p1["results"]) == 2 and len(p2["results"]) == 1
    assert set(ids(p1)).isdisjoint(ids(p2))


def test_page_beyond_end_is_empty_not_an_error():
    assert make_engine().search("java", page=50)["results"] == []


def test_metadata_breaks_ties_between_equal_text_matches():
    lexicon, postings, meta = build_index()
    # make doc 1 and doc 3 identical for word "install" except for votes
    for wid in (lexicon["install"][0],):
        postings[wid] = [[1, 0, 0, 1, 5], [3, 0, 0, 1, 5]]
    meta[3]["score"], meta[1]["score"] = 500, 0
    engine = SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta)
    assert ids(engine.search("install"))[0] == 3


def test_semantic_search_adds_similar_words():
    engine = make_engine(semantic=FakeSemantic())
    plain = engine.search("erase folder", use_semantic=False)
    assert plain["total"] == 0                    # nobody wrote "erase"
    sem = engine.search("erase folder", use_semantic=True)
    assert ids(sem) == [2]                        # doc 2 says "delete" and "folder"
    assert sem["expanded"] == {"erase": ["delete"], "folder": ["directory"]}


def test_exact_match_outranks_semantic_match():
    lexicon, postings, meta = build_index()
    engine = SearchEngine(reader=FakeReader(postings), lexicon=lexicon, doc_meta=meta,
                          semantic=FakeSemantic())
    sem = engine.search("remove", use_semantic=True)     # doc 2 has "remove" in its title
    assert ids(sem)[0] == 2


def test_dynamic_documents_are_found_and_merged():
    engine = make_engine(dynamic=FakeDynamic())
    res = engine.search("install rust")
    assert ids(res) == [100]
    res = engine.search("install")
    assert 100 in ids(res) and 0 in ids(res)       # new + old documents together
    assert engine.num_docs == 5


def test_long_queries_are_capped():
    res = make_engine().search(" ".join(["java"] * 5 + [f"w{i}" for i in range(40)]))
    assert len(res["terms"]) <= 12


def test_ranking_prefers_early_and_title():
    assert ranking.term_score(1, 0, 0, -1) > ranking.term_score(0, 0, 5, 0) > ranking.term_score(0, 0, 5, 400)
    assert ranking.term_score(0, 0, 0, -1) == 0
    assert ranking.idf(1000, 1) > ranking.idf(1000, 900)
