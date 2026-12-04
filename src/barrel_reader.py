"""
barrel_reader.py - read postings from the barrels WITHOUT loading the whole index.

A query only needs the postings of a few words. For each word we
  1. find its barrel with a binary search on the barrel word-id ranges,
  2. load that barrel's small offset table (.idx.json) - kept in an LRU cache,
  3. seek() straight to the word's line in the barrel file and read just it.
So memory stays small and a lookup touches one line, not the whole barrel.
"""
import bisect
import json
from collections import OrderedDict
from pathlib import Path

import config


class BarrelReader:
    def __init__(self, barrel_dir=config.BARREL_DIR,
                 map_path=config.BARREL_MAP_FILE, max_cached=4):
        self.barrel_dir = Path(barrel_dir)
        with open(map_path, encoding="utf-8") as f:
            self.map = json.load(f)
        self.barrels = self.map["barrels"]
        self._firsts = [b["first_word_id"] for b in self.barrels]
        self.max_cached = max_cached
        self._cache = OrderedDict()          # barrel id -> offset table (LRU)
        self._stats = {"lookups": 0, "file_opens": 0,
                       "idx_loads": 0, "cache_hits": 0}

    def barrel_for(self, word_id):
        """Return the barrel (dict from barrel_map) whose range holds word_id,
        or None if no barrel covers it."""
        i = bisect.bisect_right(self._firsts, word_id) - 1
        if i < 0 or word_id > self.barrels[i]["last_word_id"]:
            return None
        return self.barrels[i]

    def _offsets(self, barrel):
        """Offset table {"word_id": [offset, length]} of one barrel (LRU cached)."""
        bid = barrel["id"]
        if bid in self._cache:
            self._cache.move_to_end(bid)
            self._stats["cache_hits"] += 1
            return self._cache[bid]
        with open(self.barrel_dir / barrel["idx"], encoding="utf-8") as f:
            table = json.load(f)
        self._stats["idx_loads"] += 1
        self._cache[bid] = table
        if len(self._cache) > self.max_cached:
            self._cache.popitem(last=False)  # drop the least recently used
        return table

    def get_postings(self, word_id):
        """Return {"word_id", "df", "postings"} for word_id, or None."""
        self._stats["lookups"] += 1
        barrel = self.barrel_for(word_id)
        if barrel is None:
            return None
        pos = self._offsets(barrel).get(str(word_id))
        if pos is None:
            return None
        offset, length = pos
        with open(self.barrel_dir / barrel["file"], "rb") as f:
            self._stats["file_opens"] += 1
            f.seek(offset)
            return json.loads(f.read(length))

    def get_postings_many(self, word_ids):
        """Return {word_id: entry or None}. Each barrel is opened only once."""
        result = {}
        by_barrel = {}                       # barrel id -> (barrel, [word ids])
        for wid in word_ids:
            self._stats["lookups"] += 1
            barrel = self.barrel_for(wid)
            if barrel is None:
                result[wid] = None
            else:
                by_barrel.setdefault(barrel["id"], (barrel, []))[1].append(wid)

        for barrel, wids in by_barrel.values():
            table = self._offsets(barrel)
            with open(self.barrel_dir / barrel["file"], "rb") as f:
                self._stats["file_opens"] += 1
                for wid in sorted(set(wids)):    # sorted = sequential reads
                    pos = table.get(str(wid))
                    if pos is None:
                        result[wid] = None
                        continue
                    f.seek(pos[0])
                    result[wid] = json.loads(f.read(pos[1]))
        return result

    def stats(self):
        """Counters used by the benchmark."""
        return dict(self._stats, cached_barrels=len(self._cache))


if __name__ == "__main__":
    r = BarrelReader()
    e = r.get_postings(0)
    print("word 0 ->", e)
    print("stats  ->", r.stats())