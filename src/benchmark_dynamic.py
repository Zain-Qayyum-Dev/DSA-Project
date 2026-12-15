"""
benchmark_dynamic.py - how fast are new documents indexed, and does searching
keep working while they are being added?

Course limits: a new document must be searchable within 1 minute and indexing
must not block search.

Usage:   python src/benchmark_dynamic.py
Writes:  docs/dynamic_benchmark.txt
(Nothing is saved to data/added_docs.jsonl: the test index is memory-only.)
"""
import random
import threading
import time

import config
from app import build_components
from dynamic_index import DynamicIndex


def make_docs(doc_meta, n):
    """Build n realistic documents out of existing titles and snippets."""
    metas = random.sample(list(doc_meta.values()), min(n, len(doc_meta)))
    docs = []
    for i in range(n):
        m = metas[i % len(metas)]
        docs.append({"title": m["title"] + " benchmark", "tags": list(m.get("tags", []))[:3],
                     "question": (m["snippet"] + " ") * 3, "answers": [m["snippet"]]})
    return docs


def main():
    random.seed(7)
    engine, _ = build_components()
    first_id = max(engine.doc_meta) + 1
    lines = []

    # 1) one document
    dyn = DynamicIndex(first_id, persist_path=None)
    engine.dynamic = dyn
    doc = {"title": "Zyxwvutsr benchmark document", "tags": ["zyxwvutsr"],
           "question": "A unique word zyxwvutsr to find later.", "answers": []}
    start = time.perf_counter()
    dyn.add_document(doc)
    one_ms = (time.perf_counter() - start) * 1000
    found = engine.search("zyxwvutsr")["total"]
    lines.append(f"Index 1 document          : {one_ms:.2f} ms, searchable at once: {'yes' if found == 1 else 'NO'}")

    # 2) a file of 1000 documents while another thread keeps searching
    docs = make_docs(engine.doc_meta, 1000)
    queries = ["install", "ubuntu file", "how to use apt", "wifi driver", "the"]
    latencies, stop = [], threading.Event()

    def searcher():
        i = 0
        while not stop.is_set():
            start = time.perf_counter()
            engine.search(queries[i % len(queries)])
            latencies.append((time.perf_counter() - start) * 1000)
            i += 1

    thread = threading.Thread(target=searcher)
    thread.start()
    start = time.perf_counter()
    for d in docs:
        dyn.add_document(d)
    total_s = time.perf_counter() - start
    stop.set()
    thread.join()
    lines.append(f"Index 1000 documents      : {total_s:.2f} s total ({total_s:.3f} ms each, limit 60 s)")
    if latencies:
        lines.append(f"Searches during indexing  : {len(latencies)} queries answered, "
                     f"average {sum(latencies) / len(latencies):.1f} ms, slowest {max(latencies):.1f} ms")
    lines.append(f"Documents in extra index  : {dyn.num_docs}")

    text = "\n".join(lines)
    print(text)
    out = config.ROOT / "docs" / "dynamic_benchmark.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8")
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
