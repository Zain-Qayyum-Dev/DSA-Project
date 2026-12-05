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


def main():
    word_ids = load_word_ids()
    rng = random.Random(SEED)
    for k in range(1, MAX_WORDS + 1):
        queries = [rng.sample(word_ids, k) for _ in range(RUNS)]

        reader = BarrelReader()
        t_many = avg_ms(reader.get_postings_many, queries)

        reader = BarrelReader()
        t_single = avg_ms(lambda q: [reader.get_postings(w) for w in q], queries)
                # memory: fresh reader so the map and offset tables are counted
        tracemalloc.start()
        reader = BarrelReader()
        for q in queries:
            reader.get_postings_many(q)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        print(f"{k} words: many {t_many:.3f} ms | single {t_single:.3f} ms "
              f"| peak {peak / 1024:.1f} KiB")

if __name__ == "__main__":
    main()