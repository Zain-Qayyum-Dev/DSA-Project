# TechSeek - Search Engine for Technical Q&A (CS-250 DSA Project)

Search engine over the Ask Ubuntu Stack Exchange dump (CC BY-SA).
All index data is stored in plain files (no database).

## Folder layout
```
src/       all source code
tests/     unit tests
data/sample/   small test data (committed); full data is NOT on git
index/     generated index files (NOT on git)
```

## Setup
1. Install Python 3.9+.
2. Get the data: download `askubuntu.com.7z` from
   https://archive.org/download/stackexchange_20251231/stackexchange_20251231/
   and extract `Posts.xml`.
3. Create the document file (streams Posts.xml, ~minutes):
   `python src/prepare_dataset.py Posts.xml data/docs.jsonl --keep-every 3`

## Stage 2: Lexicon, Forward Index, Inverted Index
Try everything on the tiny sample first:
```
python src/build_lexicon.py data/sample/docs_mini.jsonl
```
Full data: `python src/build_lexicon.py`

### Shared rules
- Tokenizer: lowercase, words = `[a-z0-9]+`, stopwords kept, tokens > 40 chars dropped (`src/text_utils.py`).
- Fields per document: title, tags, body (= question + merged answers).
- Word ids are assigned in alphabetical order.

### Output files (in `index/`)
| File | Format |
|---|---|
| `lexicon.json` | `{"word": [word_id, doc_freq, total_freq], ...}` |
| `forward_index.jsonl` | `{"doc_id", "length", "terms": {"word_id": [title_tf, tag_tf, body_tf, first_body_pos]}}` |
| `doc_meta.jsonl` | `{"doc_id", "title", "tags", "score", "views", "answer_count", "created", "snippet"}` |
| `inverted_index.jsonl` | `{"word_id", "df", "postings": [[doc_id, title_tf, tag_tf, body_tf, first_pos], ...]}` sorted by word_id; postings sorted by doc_id |

## Tests
`python -m unittest discover -s tests -v`

## Team
See git history for each member's contributions.
