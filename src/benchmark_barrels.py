"""
benchmark_barrels.py - how fast is a postings lookup, and how much memory?

Usage:  python src/benchmark_barrels.py
"""
import json
import random
import time
import tracemalloc

import config
from barrel_reader import BarrelReader

RUNS = 100
MAX_WORDS = 5
SEED = 42
OUT_FILE = config.ROOT / "docs" / "barrel_benchmark.txt"


def load_word_ids():
    """Every word id that really exists (read from the .idx files)."""
    ids = []
    for b in BarrelReader().barrels:
        with open(config.BARREL_DIR / b["idx"], encoding="utf-8") as f:
            ids.extend(int(k) for k in json.load(f))
    return ids


def avg_ms(fn, queries):
    """Average time of fn(query) over all queries, in milliseconds."""
    start = time.perf_counter()
    for q in queries:
        fn(q)
    return (time.perf_counter() - start) / len(queries) * 1000