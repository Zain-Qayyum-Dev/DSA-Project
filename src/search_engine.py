"""
search_engine.py - answers a search query using the barrels.

Flow of one query
-----------------
  "install java ubuntu"
     1. tokenize the query with the SAME tokenizer used for indexing
     2. for each word: lexicon -> word_id -> BarrelReader -> its postings list
        (one disk read; only the barrel that holds that word is touched)
     3. AND search: keep only documents that appear in EVERY word's postings
     4. rank the surviving documents (ranking.py)
     5. cut out the requested page of results and attach title/snippet/etc.

Optional parts plug in without changing this file:
  semantic : object with  expand(word, k) -> [(similar_word, similarity), ...]
             When on, every query word becomes a GROUP "word OR similar words";
             groups are still AND-ed together.
  dynamic  : object holding documents added after the index was built, with
             postings(word) -> postings list, meta(doc_id) -> dict, num_docs.
             Its results are merged with the barrels' at query time.
"""
import heapq
import json
import time
from itertools import chain

import config
import ranking
from build_lexicon import load_lexicon
from text_utils import read_jsonl, tokenize

MAX_PAGE = 200          # nobody needs page 201; keeps top-k cheap
MAX_QUERY_WORDS = 12    # protects the server from absurdly long queries


ASKUBUNTU_URL = "https://askubuntu.com/questions/"


def source_url(doc_id):
    """The original page. Only documents from the dump have one; documents the
    user adds later get no link."""
    return ASKUBUNTU_URL + str(doc_id)


def load_doc_meta(path=config.DOC_META_FILE):
    """doc_meta.jsonl -> {doc_id: {title, tags, score, ...}} (kept in RAM)."""
    return {m["doc_id"]: m for m in read_jsonl(path)}


def _default_reader():
    """Open the barrels written by build_barrels.py (needs index/barrels/)."""
    from barrel_reader import BarrelReader
    if not config.BARREL_MAP_FILE.exists():
        raise FileNotFoundError(
            f"{config.BARREL_MAP_FILE} not found - run: python src/run_pipeline.py")
    return BarrelReader()


def as_postings(raw):
    """Accept what a barrel reader may return and give back a plain postings list.

    Wanted:  [[doc_id, title_tf, tag_tf, body_tf, first_pos], ...]
    Also OK: the whole index record {"word_id":..., "df":..., "postings": [...]}
             or that record as a JSON string.
    """
    if isinstance(raw, (str, bytes)):
        raw = json.loads(raw)
    if isinstance(raw, dict):
        raw = raw.get("postings", [])
    return raw or []


class SearchEngine:
    def __init__(self, reader=None, lexicon=None, doc_meta=None,
                 semantic=None, dynamic=None):
        self.lexicon = lexicon if lexicon is not None else load_lexicon()
        self.doc_meta = doc_meta if doc_meta is not None else load_doc_meta()
        self.reader = reader if reader is not None else _default_reader()
        self.semantic = semantic
        self.dynamic = dynamic
        self._base_docs = len(self.doc_meta)

    # ------------------------------------------------------------------
    @property
    def num_docs(self):
        extra = self.dynamic.num_docs if self.dynamic else 0
        return self._base_docs + extra

    def _meta(self, doc_id):
        meta = self.doc_meta.get(doc_id)
        if meta is None and self.dynamic:
            meta = self.dynamic.meta(doc_id)
        return meta or {}

    # ------------------------------------------------------------------
    def _word_scores(self, word, weight, n_docs):
        """{doc_id: score} for ONE word over the barrels (+ dynamic docs)."""
        postings = []
        entry = self.lexicon.get(word)
        if entry is not None:
            postings = as_postings(self.reader.get_postings(entry[0]))
        extra = self.dynamic.postings(word) if self.dynamic else []
        df = len(postings) + len(extra)
        if df == 0:
            return {}
        idf = ranking.idf(n_docs, df) * weight
        term_score = ranking.term_score
        return {p[0]: idf * term_score(p[1], p[2], p[3], p[4])
                for p in chain(postings, extra)}

    def _group_scores(self, members, n_docs):
        """members = [(word, weight), ...] -> {doc_id: score} for a whole group.
        A document matches the group if it contains ANY member word."""
        merged = None
        for word, weight in members:
            scores = self._word_scores(word, weight, n_docs)
            if merged is None:
                merged = scores
            else:
                for doc_id, s in scores.items():
                    merged[doc_id] = merged.get(doc_id, 0.0) + s
        return merged or {}

    # ------------------------------------------------------------------
    def search(self, query, page=1, per_page=10, use_semantic=False, max_expand=3):
        """Run a query. Returns a dict ready to be sent to the browser as JSON."""
        started = time.perf_counter()
        page = max(1, min(int(page), MAX_PAGE))
        per_page = max(1, min(int(per_page), 50))

        words = list(dict.fromkeys(tokenize(query)))[:MAX_QUERY_WORDS]  # unique, ordered
        expanded = {}
        groups = []
        for word in words:
            members = [(word, 1.0)]
            if use_semantic and self.semantic is not None:
                similar = [(w, s) for w, s in self.semantic.expand(word, max_expand)
                           if w != word and w not in words]
                if similar:
                    expanded[word] = [w for w, _ in similar]
                    members += [(w, ranking.SEMANTIC_WEIGHT * s) for w, s in similar]
            groups.append(members)

        results, total = [], 0
        if groups:
            n_docs = self.num_docs
            maps = [self._group_scores(m, n_docs) for m in groups]
            maps.sort(key=len)                       # intersect from the smallest
            matched = maps[0].keys()
            for other in maps[1:]:
                matched = matched & other.keys()     # AND
                if not matched:
                    break
            total = len(matched)
            scored = []
            for doc_id in matched:
                text_score = sum(m[doc_id] for m in maps)
                scored.append((text_score + ranking.meta_bonus(self._meta(doc_id)), -doc_id))
            top = heapq.nlargest(page * per_page, scored)[(page - 1) * per_page:]
            for score, neg_id in top:
                doc_id = -neg_id
                meta = self._meta(doc_id)
                results.append({
                    "doc_id": doc_id,
                    "title": meta.get("title", ""),
                    "tags": meta.get("tags", []),
                    "votes": meta.get("score", 0),
                    "views": meta.get("views", 0),
                    "answers": meta.get("answer_count", 0),
                    "created": meta.get("created", ""),
                    "snippet": meta.get("snippet", ""),
                    "relevance": round(score, 2),
                    "url": source_url(doc_id) if doc_id in self.doc_meta else None,
                })

        pages = (total + per_page - 1) // per_page
        return {
            "query": query,
            "terms": words,
            "expanded": expanded,
            "total": total,
            "page": page,
            "pages": min(pages, MAX_PAGE),
            "per_page": per_page,
            "took_ms": round((time.perf_counter() - started) * 1000, 1),
            "results": results,
        }
