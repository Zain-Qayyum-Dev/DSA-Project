"""
config.py - one place for paths and constants, so every script agrees.

If a path or a limit changes, we edit it here and nowhere else.
All paths are built from ROOT (the techseek/ folder), so the project
works no matter which folder you run it from.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---- input data --------------------------------------------------------
DATA_DIR = ROOT / "data"
DOCS_FILE = DATA_DIR / "docs.jsonl"                      # full subset (NOT on git)
SAMPLE_DIR = DATA_DIR / "sample"
MINI_SAMPLE_FILE = SAMPLE_DIR / "docs_mini.jsonl"        # 6 hand-made docs
SAMPLE_DOCS_FILE = SAMPLE_DIR / "docs_sample.jsonl"      # ~1000 real docs

# ---- output indexes (all plain files, no database) ---------------------
INDEX_DIR = ROOT / "index"                               # NOT on git
LEXICON_FILE = INDEX_DIR / "lexicon.json"
FORWARD_INDEX_FILE = INDEX_DIR / "forward_index.jsonl"
DOC_META_FILE = INDEX_DIR / "doc_meta.jsonl"
INVERTED_INDEX_FILE = INDEX_DIR / "inverted_index.jsonl"

# ---- tokenizer settings ------------------------------------------------
MAX_TOKEN_LEN = 40   # longer "words" are code/hash junk and bloat the lexicon
# ---- barrels (Stage 3) ----
BARREL_DIR = INDEX_DIR / "barrels"
BARREL_MAP_FILE = INDEX_DIR / "barrel_map.json"
TARGET_POSTINGS_PER_BARREL = 400_000