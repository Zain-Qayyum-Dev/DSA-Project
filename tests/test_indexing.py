"""Tests for the inverted index (run: python -m unittest discover -s tests -v)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from text_utils import tokenize, doc_fields, read_jsonl      # noqa: E402
from build_lexicon import build_lexicon                      # noqa: E402
from build_forward_index import build_forward_index          # noqa: E402
from build_inverted_index import build_inverted_index        # noqa: E402

DOCS = ROOT / "data" / "sample" / "docs_mini.jsonl"


class TestInvertedIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        _, cls.lex, _ = build_lexicon(DOCS, d / "lex.json")
        build_forward_index(DOCS, cls.lex, d / "fwd.jsonl", d / "meta.jsonl")
        # tiny range_size on purpose, so several passes are tested
        build_inverted_index(d / "fwd.jsonl", d / "inv.jsonl",
                             len(cls.lex), range_size=20)
        cls.inv = list(read_jsonl(d / "inv.jsonl"))
        cls.docs = {x["id"]: x for x in read_jsonl(DOCS)}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_df_equals_number_of_postings(self):
        for e in self.inv:
            self.assertEqual(e["df"], len(e["postings"]))

    def test_word_ids_ascending(self):
        ids = [e["word_id"] for e in self.inv]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), len(set(ids)))

    def test_postings_sorted_by_doc_id(self):
        for e in self.inv:
            ds = [p[0] for p in e["postings"]]
            self.assertEqual(ds, sorted(ds))

    def test_df_matches_lexicon(self):
        id_to_word = {v[0]: w for w, v in self.lex.items()}
        for e in self.inv:
            self.assertEqual(e["df"], self.lex[id_to_word[e["word_id"]]][1])

    def test_every_listed_doc_really_contains_word(self):
        id_to_word = {v[0]: w for w, v in self.lex.items()}
        for e in self.inv:
            word = id_to_word[e["word_id"]]
            for doc_id, t, g, b, pos in e["postings"]:
                title, tags, body = doc_fields(self.docs[doc_id])
                self.assertIn(word, title + tags + body)
                self.assertEqual((t, g, b),
                                 (title.count(word), tags.count(word), body.count(word)))

    def test_every_word_is_indexed(self):
        self.assertEqual(len(self.inv), len(self.lex))


if __name__ == "__main__":
    unittest.main()