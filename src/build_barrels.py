"""
build_barrels.py - Stage 3: split the inverted index into BARRELS.

Why barrels?
------------
The inverted index is too big to load into RAM at once.  A barrel is a
smaller file holding the postings of a consecutive RANGE of word ids, so a
query only ever touches the few barrels that contain its words.

How we split
------------
inverted_index.jsonl is already sorted by word_id.  We read it once, line by
line, and start a new barrel whenever the current one would exceed
TARGET_POSTINGS_PER_BARREL postings.  Splitting by number of postings (not by
number of words) keeps the barrels about the same SIZE, because common words
such as "the" have huge postings lists while rare words have tiny ones.
A word's postings are never split across two barrels.

Files written
-------------
index/barrels/barrel_000.jsonl      same lines as inverted_index.jsonl
index/barrels/barrel_000.idx.json   {"word_id": [byte_offset, byte_length]}
index/barrel_map.json               list of barrels and their word-id ranges

The .idx file lets a reader jump (seek) straight to one word's line inside a
barrel instead of scanning the whole barrel.

Usage:
    python src/build_barrels.py
    python src/build_barrels.py --target 200000
"""
import argparse
import json
import time
from pathlib import Path

import config


def _barrel_names(barrel_id):
    return f"barrel_{barrel_id:03d}.jsonl", f"barrel_{barrel_id:03d}.idx.json"


def build_barrels(inv_path=config.INVERTED_INDEX_FILE,
                  out_dir=config.BARREL_DIR,
                  map_path=config.BARREL_MAP_FILE,
                  target_postings=config.TARGET_POSTINGS_PER_BARREL):
    """Split the inverted index into barrels. Returns the barrel map (dict)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    map_path.parent.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("barrel_*"):          # remove barrels of a previous run
        old.unlink()

    barrels = []        # metadata for barrel_map.json
    state = {"f": None, "idx": {}, "offset": 0, "postings": 0, "words": 0,
             "first": None, "last": None, "id": -1}

    def start_barrel():
        state["id"] += 1
        data_name, _ = _barrel_names(state["id"])
        state.update(f=open(out_dir / data_name, "wb"), idx={}, offset=0,
                     postings=0, words=0, first=None, last=None)

    def close_barrel():
        state["f"].close()
        data_name, idx_name = _barrel_names(state["id"])
        with open(out_dir / idx_name, "w", encoding="utf-8") as f:
            json.dump(state["idx"], f, separators=(",", ":"))
        barrels.append({
            "id": state["id"], "file": data_name, "idx": idx_name,
            "first_word_id": state["first"], "last_word_id": state["last"],
            "num_words": state["words"], "num_postings": state["postings"],
            "size_bytes": state["offset"],
        })

    previous_word_id = -1
    try:
        with open(inv_path, "rb") as src:         # binary mode => exact byte offsets
            for raw in src:
                raw = raw.rstrip(b"\r\n")
                if not raw:
                    continue
                entry = json.loads(raw)
                word_id, n_postings = entry["word_id"], entry["df"]
                if word_id <= previous_word_id:
                    raise ValueError("inverted index must be sorted by word_id "
                                     f"(got {word_id} after {previous_word_id})")
                previous_word_id = word_id

                # Open the first barrel, or roll over to a new one when this
                # word would push the current barrel past the target size.
                if state["f"] is None:
                    start_barrel()
                elif (state["postings"] > 0
                      and state["postings"] + n_postings > target_postings):
                    close_barrel()
                    start_barrel()

                line = raw + b"\n"
                state["f"].write(line)
                state["idx"][str(word_id)] = [state["offset"], len(raw)]
                state["offset"] += len(line)
                state["postings"] += n_postings
                state["words"] += 1
                if state["first"] is None:
                    state["first"] = word_id
                state["last"] = word_id

        if state["f"] is not None:
            close_barrel()
    finally:
        if state["f"] is not None and not state["f"].closed:
            state["f"].close()                    # never leak a file on errors

    barrel_map = {
        "format_version": 1,
        "target_postings": target_postings,
        "num_barrels": len(barrels),
        "total_words": sum(b["num_words"] for b in barrels),
        "total_postings": sum(b["num_postings"] for b in barrels),
        "barrels": barrels,
    }
    with open(map_path, "w", encoding="utf-8") as f:
        json.dump(barrel_map, f, indent=1)
    return barrel_map


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(config.INVERTED_INDEX_FILE))
    ap.add_argument("--target", type=int, default=config.TARGET_POSTINGS_PER_BARREL,
                    help="max postings per barrel")
    args = ap.parse_args()

    start = time.time()
    m = build_barrels(inv_path=Path(args.input), target_postings=args.target)
    sizes = [b["size_bytes"] for b in m["barrels"]]
    print(f"Barrels written : {m['num_barrels']}")
    print(f"Words / postings: {m['total_words']} / {m['total_postings']}")
    if sizes:
        print(f"Barrel size     : smallest {min(sizes)/1e6:.2f} MB, "
              f"largest {max(sizes)/1e6:.2f} MB")
    print(f"Map file        : {config.BARREL_MAP_FILE}")
    print(f"Time            : {time.time() - start:.1f}s")