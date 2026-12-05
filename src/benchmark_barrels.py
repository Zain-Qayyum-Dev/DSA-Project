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
    info = BarrelReader().map

    lines = [
        "Barrel lookup benchmark",
        f"barrels={info['num_barrels']}  words={info['total_words']}  "
        f"postings={info['total_postings']}",
        f"{RUNS} random queries per row, words drawn uniformly from the index "
        f"(seed {SEED})",
        "'many' = get_postings_many (one call); 'single' = get_postings per word",
        "",
        f"{'words':>5} | {'many (ms)':>10} | {'single (ms)':>11} | "
        f"{'peak mem (KiB)':>14} | {'idx loads':>9}",
        "-" * 62,
    ]

    for k in range(1, MAX_WORDS + 1):
        queries = [rng.sample(word_ids, k) for _ in range(RUNS)]

        reader = BarrelReader()
        t_many = avg_ms(reader.get_postings_many, queries)

        reader = BarrelReader()
        t_single = avg_ms(lambda q: [reader.get_postings(w) for w in q], queries)

        tracemalloc.start()
        reader = BarrelReader()
        for q in queries:
            reader.get_postings_many(q)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        lines.append(f"{k:>5} | {t_many:>10.3f} | {t_single:>11.3f} | "
                     f"{peak / 1024:>14.1f} | {reader.stats()['idx_loads']:>9}")

    text = "\n".join(lines)
    print(text)
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(text + "\n", encoding="utf-8")
    print(f"\nSaved to {OUT_FILE}")

if __name__ == "__main__":
    main()