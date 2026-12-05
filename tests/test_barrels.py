"""
Tests for the barrel reader. Requires the index to be built first:
    python src/run_pipeline.py data/sample/docs_sample.jsonl
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import config
from barrel_reader import BarrelReader

pytestmark = pytest.mark.skipif(
    not (config.INVERTED_INDEX_FILE.exists() and config.BARREL_MAP_FILE.exists()),
    reason="index not built - run src/run_pipeline.py first",
)


def read_inverted():
    """Yield each entry of inverted_index.jsonl (streamed, one line at a time)."""
    with open(config.INVERTED_INDEX_FILE, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


@pytest.fixture(scope="module")
def reader():
    return BarrelReader()



def test_get_postings_matches_inverted_index_for_every_word(reader):
    checked = 0
    for entry in read_inverted():
        assert reader.get_postings(entry["word_id"]) == entry, \
            f"mismatch for word_id {entry['word_id']}"
        checked += 1
    assert checked == reader.map["total_words"]


def test_get_postings_many_matches_get_postings(reader):
    batch = []

    def check(entries):
        ids = [e["word_id"] for e in entries]
        many = reader.get_postings_many(ids)
        assert set(many) == set(ids)
        for wid in ids:
            assert many[wid] == reader.get_postings(wid), f"mismatch for {wid}"

    for entry in read_inverted():
        batch.append(entry)
        if len(batch) == 100:
            check(batch)
            batch = []
    if batch:
        check(batch)

def test_unknown_word_id_returns_none(reader):
    last = reader.barrels[-1]["last_word_id"]
    assert reader.get_postings(last + 1) is None          # above every barrel
    assert reader.get_postings(last + 1_000_000) is None
    assert reader.get_postings(-1) is None                # below every barrel


def test_get_postings_many_handles_duplicates_and_unknowns(reader):
    last = reader.barrels[-1]["last_word_id"]
    first = reader.barrels[0]["first_word_id"]
    ids = [first, first, last, last + 1]
    many = reader.get_postings_many(ids)
    assert many[first] == reader.get_postings(first)
    assert many[last] == reader.get_postings(last)
    assert many[last + 1] is None


def test_gap_inside_barrel_range_returns_none(reader):
    """An id that lies inside a barrel's range but is not in the index."""
    for b in reader.barrels:
        with open(config.BARREL_DIR / b["idx"], encoding="utf-8") as f:
            present = {int(k) for k in json.load(f)}
        for wid in range(b["first_word_id"], b["last_word_id"]):
            if wid not in present:
                assert reader.get_postings(wid) is None
                assert reader.get_postings_many([wid])[wid] is None
                return
    pytest.skip("no gaps in word ids (every id from 0 is present)")