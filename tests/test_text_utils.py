"""Tests for the tokenizer and the lexicon builder (run: python -m unittest)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from text_utils import tokenize, doc_fields          # noqa: E402
from build_lexicon import build_lexicon              # noqa: E402


class TestTokenizer(unittest.TestCase):
    def test_lowercase_and_split(self):
        self.assertEqual(tokenize("Apt-GET Install!"), ["apt", "get", "install"])

    def test_keeps_stopwords(self):
        self.assertIn("and", tokenize("Data structures and Algorithms"))

    def test_drops_very_long_junk(self):
        self.assertEqual(tokenize("ok " + "x" * 60), ["ok"])

    def test_doc_fields(self):
        doc = {"title": "Boot Password", "tags": ["boot", "login-screen"],
               "question": "How to skip it", "answers": ["Use autologin"]}
        title, tags, body = doc_fields(doc)
        self.assertEqual(title, ["boot", "password"])
        self.assertEqual(tags, ["boot", "login", "screen"])
        self.assertEqual(body, ["how", "to", "skip", "it", "use", "autologin"])


class TestLexicon(unittest.TestCase):
    def test_ids_counts_and_order(self):
        docs = [{"title": "b a", "tags": [], "question": "a a", "answers": []},
                {"title": "c", "tags": [], "question": "a", "answers": []}]
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "docs.jsonl"
            src.write_text("\n".join(json.dumps(x) for x in docs), encoding="utf-8")
            n, lex, _ = build_lexicon(src, Path(d) / "lex.json")
        self.assertEqual(n, 2)
        self.assertEqual(lex["a"], [0, 2, 4])   # id 0, in 2 docs, 4 times
        self.assertEqual(lex["b"], [1, 1, 1])
        self.assertEqual(lex["c"], [2, 1, 1])


if __name__ == "__main__":
    unittest.main()
