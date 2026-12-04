"""Tests for build_barrels.py (run: python -m unittest discover -s tests -v)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from build_barrels import build_barrels          # noqa: E402


def write_inverted(path, dfs, first_id=0):
    """Write a tiny inverted index: word_id i has dfs[i] postings."""
    with open(path, "w", encoding="utf-8") as f:
        for i, df in enumerate(dfs):
            postings = [[d, 1, 0, 1, 0] for d in range(df)]
            f.write(json.dumps({"word_id": first_id + i, "df": df,
                                "postings": postings}) + "\n")


class TestBuildBarrels(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.inv = self.dir / "inv.jsonl"
        self.dfs = [3, 1, 4, 1, 5, 9, 2, 25, 6, 5, 3]      # word 7 is "huge"
        write_inverted(self.inv, self.dfs)
        self.map = build_barrels(self.inv, self.dir / "b", self.dir / "map.json",
                                 target_postings=10)

    def tearDown(self):
        self.tmp.cleanup()

    def test_totals(self):
        self.assertEqual(self.map["total_words"], len(self.dfs))
        self.assertEqual(self.map["total_postings"], sum(self.dfs))

    def test_ranges_are_contiguous_and_cover_all_words(self):
        bs = self.map["barrels"]
        self.assertEqual(bs[0]["first_word_id"], 0)
        self.assertEqual(bs[-1]["last_word_id"], len(self.dfs) - 1)
        for a, b in zip(bs, bs[1:]):
            self.assertEqual(b["first_word_id"], a["last_word_id"] + 1)

    def test_size_limit_except_for_single_huge_word(self):
        for b in self.map["barrels"]:
            if b["num_postings"] > 10:
                self.assertEqual(b["num_words"], 1)        # oversized => alone

    def test_offsets_point_to_the_right_line(self):
        for b in self.map["barrels"]:
            idx = json.loads((self.dir / "b" / b["idx"]).read_text())
            with open(self.dir / "b" / b["file"], "rb") as f:
                for word_id, (offset, length) in idx.items():
                    f.seek(offset)
                    entry = json.loads(f.read(length))
                    self.assertEqual(entry["word_id"], int(word_id))
                    self.assertEqual(entry["df"], self.dfs[int(word_id)])

    def test_unsorted_input_is_rejected(self):
        bad = self.dir / "bad.jsonl"
        write_inverted(bad, [1, 1])
        lines = bad.read_text().splitlines()
        bad.write_text("\n".join(reversed(lines)) + "\n")
        with self.assertRaises(ValueError):
            build_barrels(bad, self.dir / "b2", self.dir / "m2.json", 10)


if __name__ == "__main__":
    unittest.main()