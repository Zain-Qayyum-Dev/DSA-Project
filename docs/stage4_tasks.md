# Stage 4 - who does what (final steps)

Deadline: everything pushed by **Tue 15 Dec, 6 PM**. Submission on LMS: **Wed 16 Dec, 11:59 PM** (we submit tonight).

Order matters: **A pushes first**, then B and C pull, add their files, push.
Commit in small steps (5+ commits each), `git pull` before `git push`, never commit
`index/`, `data/docs.jsonl`, `Posts.xml`, or `glove*.gz`.

| Who | Files | Tests |
|---|---|---|
| A | `src/ranking.py`, `src/search_engine.py`, `src/app.py`, `web/`, `src/benchmark_search.py` | `tests/test_search_engine.py`, `tests/test_app.py` |
| B | `src/autocomplete.py`, `src/semantic.py`, `src/build_embeddings.py` | `tests/test_autocomplete.py`, `tests/test_semantic.py` |
| C | `src/dynamic_index.py`, `src/ingest.py`, `src/benchmark_dynamic.py` | `tests/test_dynamic_index.py` |

The app loads B's and C's files automatically (see the top of `src/app.py`).

## What each person must be able to explain in the viva

**A** - How a query travels: tokenise -> lexicon -> BarrelReader -> postings -> AND (intersect doc ids, smallest first) -> score -> top page.
Why score = idf x (title 5 / tag 3 / log body count / early position) + votes/answers/views. Why top-k uses a heap. How the UI talks to the API.

**B** - Trie: one node per letter, every node stores its top-5 words by document frequency, so a suggestion costs one step per typed letter, not a scan of 300,000 words.
Why only words with doc_freq >= 3. GloVe: a word is a list of 50 numbers, similar meaning = similar numbers; cosine similarity = dot product of unit vectors;
why only lexicon words are kept; why a threshold (0.7); the limit (general English, not Ubuntu-specific, so some neighbours are noisy).

**C** - Why a separate in-memory index (rebuilding barrels takes minutes); same tokenizer and same 5-number posting format as the barrels so ranking treats new and old documents equally;
the lock (a search never sees half an update; uploads run in a background thread); `data/added_docs.jsonl` makes documents survive a restart; what ingest rejects and why.

## Joint checklist before submission

- [ ] `python -m pytest tests -v` passes on a **fresh clone** (54 tests)
- [ ] `python src/app.py`: search, autocomplete, semantic switch, add document, upload all work
- [ ] README has the Stage 4 section with names and CMS IDs filled in
- [ ] each member has 5+ commits in this stage
- [ ] `docs/search_benchmark.txt`, `docs/dynamic_benchmark.txt` and 3 screenshots in `docs/screenshots/` come from the full data
