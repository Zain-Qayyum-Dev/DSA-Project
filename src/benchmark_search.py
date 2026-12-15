"""
benchmark_search.py - end-to-end speed and memory check of the whole engine.

It times complete searches (lexicon + barrel read from disk + AND + ranking +
page of results) for:
  * very common words   (worst case: huge postings lists)
  * random words        (typical case)
  * 2, 3, 4 and 5 word queries made of common words
and, if autocomplete.py exists, the time of one suggestion.

Course limits:  1 word < 500 ms,  5 words < 1500 ms,  suggestion < 100 ms,
                RAM <= 2048 MB.

Usage:   python src/benchmark_search.py
Writes:  docs/search_benchmark.txt
"""
import random
import statistics
import time

import config
from app import build_components, memory_mb

COMMON = ["the", "to", "install", "ubuntu", "file", "how", "use", "apt", "get", "sudo"]


def timed(fn, repeats=1):
    ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        ms.append((time.perf_counter() - start) * 1000)
    return ms


def main():
    random.seed(42)
    started = time.perf_counter()
    engine, parts = build_components()
    load_s = time.perf_counter() - started
    words = [w for w in COMMON if w in engine.lexicon]
    vocab = list(engine.lexicon)

    groups = {"1 common word": [[w] for w in words]}
    groups["1 random word"] = [[random.choice(vocab)] for _ in range(50)]
    for n in (2, 3, 4, 5):
        groups[f"{n} common words"] = [random.sample(words, n) for _ in range(20)]

    lines = [f"Engine loaded in {load_s:.1f} s, {engine.num_docs} documents, "
             f"{len(engine.lexicon)} words, memory {memory_mb()} MB", "",
             f"{'query group':<18}{'avg ms':>9}{'max ms':>9}   limit"]
    limits = {"1": 500, "2": 1500, "3": 1500, "4": 1500, "5": 1500}
    worst_ok = True
    for name, queries in groups.items():
        ms = []
        for q in queries:
            ms += timed(lambda q=q: engine.search(" ".join(q)))
        limit = limits[name[0]]
        worst_ok &= max(ms) < limit
        lines.append(f"{name:<18}{statistics.mean(ms):>9.1f}{max(ms):>9.1f}   <{limit}"
                     f"  {'ok' if max(ms) < limit else 'TOO SLOW'}")

    if engine.semantic is not None:
        ms = []
        for q in [random.sample(words, 3) for _ in range(20)]:
            ms += timed(lambda q=q: engine.search(" ".join(q), use_semantic=True))
        lines.append(f"{'3 words, semantic':<18}{statistics.mean(ms):>9.1f}{max(ms):>9.1f}   <1500")

    ac = parts["autocomplete"]
    if ac is not None:
        ms = []
        for w in random.sample(vocab, 200):
            ms += timed(lambda w=w: ac.suggest(w[:3], 5))
        lines.append(f"{'autocomplete':<18}{statistics.mean(ms):>9.2f}{max(ms):>9.2f}   <100"
                     f"  {'ok' if max(ms) < 100 else 'TOO SLOW'}")

    lines += ["", f"Memory after all queries: {memory_mb()} MB   (limit 2048 MB)"]
    text = "\n".join(lines)
    print(text)
    out = config.ROOT / "docs" / "search_benchmark.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8")
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
