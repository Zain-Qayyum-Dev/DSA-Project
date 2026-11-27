"""
text_utils.py - the tokenizer and helpers shared by EVERY indexing step.

The lexicon, forward index and inverted index must all split text into
words in exactly the same way. If they didn't, a word could exist in one
index and be missing from another. So the rules live here, once.
"""
import json
import re

from config import MAX_TOKEN_LEN

# A "word" = a run of lowercase letters/digits.  "apt-get" -> "apt", "get".
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text):
    """Lowercase the text and return its list of words (stopwords are KEPT,
    because a query like 'data structures and algorithms' must match 'and')."""
    return [t for t in TOKEN_RE.findall(text.lower()) if len(t) <= MAX_TOKEN_LEN]


def doc_fields(doc):
    """Split one document into the three fields used for ranking.

    Returns (title_tokens, tag_tokens, body_tokens), where
    body = question text followed by the merged answers.
    The ORDER of body_tokens matters: the forward index records the
    position of a word's first appearance in this list.
    """
    title = tokenize(doc.get("title", ""))
    tags = tokenize(" ".join(doc.get("tags", [])))
    body = tokenize(doc.get("question", "") + " " + " ".join(doc.get("answers", [])))
    return title, tags, body


def read_jsonl(path):
    """Yield one dict per line of a .jsonl file, one at a time, so a huge
    file never has to fit in memory."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)
