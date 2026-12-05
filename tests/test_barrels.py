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