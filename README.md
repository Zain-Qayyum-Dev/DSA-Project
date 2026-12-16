# TechSeek - Search Engine for Technical Q&A (CS-250 DSA Project)

TechSeek is a search engine over the Ask Ubuntu Stack Exchange dump. All index data is stored in plain files (no database).

## Folder layout
```
src/           all source code
tests/         unit tests
data/sample/   small test data (committed); full data is NOT on git
index/         generated index files (NOT on git)
```

## Setup
1. Install Python 3.9+. Stage 2 uses only the standard library.
2. Get the data: download `askubuntu.com.7z` from
   https://archive.org/download/stackexchange_20251231/stackexchange_20251231/
   and extract `Posts.xml`.
3. Create the document file (streams `Posts.xml`, takes a few minutes):
   ```
   python src/prepare_dataset.py Posts.xml data/docs.jsonl --keep-every 3
   ```
   Our run produced 97,200 documents with a median of 166 words per document.

## Stage 2: Lexicon, Forward Index, Inverted Index

### Run the pipeline
Try everything on the sample data first (about 1,000 documents):
```
python src/run_pipeline.py data/sample/docs_sample.jsonl
```
On the full data:
```
python src/run_pipeline.py
```
The pipeline builds, in order: the lexicon, the forward index (plus document metadata), and the inverted index. It prints the time each step takes. Each step can also be run on its own:
```
python src/build_lexicon.py data/sample/docs_mini.jsonl
python src/build_forward_index.py data/sample/docs_mini.jsonl
```

### Shared rules
- Tokenizer: lowercase, words are `[a-z0-9]+`, stopwords are kept, tokens longer than 40 characters are dropped (`src/text_utils.py`).
- Fields per document: title, tags, body (question plus merged answers).
- Word ids are assigned in alphabetical order.

### Output files (in `index/`)
| File | Format |
|---|---|
| `lexicon.json` | `{"word": [word_id, doc_freq, total_freq], ...}` |
| `forward_index.jsonl` | `{"doc_id", "length", "terms": {"word_id": [title_tf, tag_tf, body_tf, first_body_pos]}}` |
| `doc_meta.jsonl` | `{"doc_id", "title", "tags", "score", "views", "answer_count", "created", "snippet"}` |
| `inverted_index.jsonl` | `{"word_id", "df", "postings": [[doc_id, title_tf, tag_tf, body_tf, first_pos], ...]}`, sorted by word_id, postings sorted by doc_id |

### Design notes
- The inverted index is built in word-id ranges, so memory stays low on the full dataset.
- Postings are sorted by doc_id, ready for multi-word search and for splitting into barrels (next deliverable).

## Tests
```
pip install pytest
python -m pytest tests -v
```
## Building the index, running tests and benchmark

Build the whole index (lexicon, forward index, inverted index, barrels):

```
python src/run_pipeline.py
```

To use the small sample instead of the full dataset:

```
python src/run_pipeline.py data/sample/docs_sample.jsonl
```

Run the barrel reader tests (the index must be built first):

```
python -m pytest tests/test_barrels.py -v
```

Run the lookup benchmark (results are saved to `docs/barrel_benchmark.txt`):

```
python src/benchmark_barrels.py
```

## Dataset and license
Ask Ubuntu posts from the Stack Exchange data dump (community release, data up to 2025-12-31). Content is licensed under Creative Commons Attribution-ShareAlike: CC BY-SA 2.5 (before 2011-04-08), 3.0 (2011-04-08 to 2018-05-01), and 4.0 (after 2018-05-01). Credit goes to Stack Exchange and the original authors.

## Team
| Name | CMS ID | Contribution |
|---|---|---|
| Muhammad Saadain Zahid | 540229 | Repo setup, tokenizer and config, dataset parser, lexicon,barrel builder |
| Aiman Asghar | 560448 | Forward index and document metadata |
| Muhammad Zain Qayuum | 542221 | Inverted index, pipeline script, indexing tests |

See the git history for each member's commits.

## Stage 3: Barrels

The inverted index is split into barrels, so a query reads only the files that hold its words instead of loading the whole index.

### Run
```
python src/run_pipeline.py data/sample/docs_sample.jsonl   # includes the barrels step
python src/build_barrels.py                                # barrels only, from index/inverted_index.jsonl
python src/benchmark_barrels.py                            # lookup timings and memory
```

### How barrels work
- Each barrel holds the postings of a consecutive range of word ids.
- Barrels are split by number of postings (not number of words), so they end up about the same size. Common words like "the" have very large postings lists.
- A word is never split across two barrels.
- Each barrel has an offset table, so the reader can seek straight to one word.
- `BarrelReader` (`src/barrel_reader.py`) finds the barrel with a binary search and keeps only a few offset tables in memory (LRU cache).

### Output files (in `index/`)
| File | Contents |
|---|---|
| `barrels/barrel_000.jsonl`, ... | same lines as `inverted_index.jsonl`, for one word-id range |
| `barrels/barrel_000.idx.json` | `{"word_id": [byte_offset, byte_length]}` |
| `barrel_map.json` | list of barrels with `first_word_id`, `last_word_id`, `num_words`, `num_postings`, `size_bytes` |

Full-data results (97,200 documents): 32 barrels, 335,757 words, 12,332,642 postings. Pipeline total 180 s. Single-word lookup about 12-18 ms, 5-word lookup about 135-153 ms, peak memory about 41 MB (see docs/barrel_benchmark.txt).
## Stage 4 - Search engine, web UI and testing

TechSeek answers a query by reading only the barrels that hold the query words.

```
browser  ->  Flask (src/app.py)  ->  SearchEngine (src/search_engine.py)
                                       |- lexicon.json            word -> word_id
                                       |- BarrelReader            postings of a word (one disk read)
                                       |- DynamicIndex            documents added after the build
                                       |- SemanticExpander        similar words (GloVe)
                                       '- ranking.py              scores
             Autocomplete (trie)  <-  /api/suggest
```

### Run it

```
pip install -r requirements.txt
python src/run_pipeline.py            # builds the indexes and barrels (once)
python src/build_embeddings.py glove-wiki-gigaword-50.gz   # semantic search (once)
python src/app.py                     # open http://127.0.0.1:5000
python -m pytest tests -v             # all tests
python src/benchmark_search.py        # speed + memory -> docs/search_benchmark.txt
python src/benchmark_dynamic.py       # adding documents -> docs/dynamic_benchmark.txt
```

GloVe 50d (66 MB) is downloaded from
https://github.com/RaRe-Technologies/gensim-data/releases/download/glove-wiki-gigaword-50/glove-wiki-gigaword-50.gz
and is **not** committed.

### Features

| Feature | Where |
|---|---|
| Single-word and multi-word (AND) search | `src/search_engine.py` |
| Ranking: frequency (log body count, idf), position (title 5, tag 3, early body), metadata (votes, answers, views) | `src/ranking.py` |
| Autocomplete: trie, top-5 per node, under 1 ms | `src/autocomplete.py` |
| Semantic search: GloVe vectors, cosine similarity, similar words count half | `src/semantic.py`, `src/build_embeddings.py` |
| Add documents: manual form, JSON / JSONL / TXT upload, searchable at once, saved in `data/added_docs.jsonl` | `src/dynamic_index.py`, `src/ingest.py` |
| Web UI: search, autocomplete dropdown, pagination, highlighting, add-content page | `src/app.py`, `web/` |

### Stage 4 team work
- Saadain (540229): ranking, search engine, Flask app, web UI
- Aiman Asghar (560448): inverted index, barrel reader, autocomplete, semantic search
- Muhammad Zain Qayuum (542221): forward index, pipeline, tests, dynamic index, upload
## Live demo
https://techseek.onrender.com (Render free tier, 1,003 document sample). The full 97,200 document version runs locally.