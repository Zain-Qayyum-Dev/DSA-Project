"""
ingest.py - turn an uploaded file into a list of documents.

Accepted files
  .json   a list of documents, or a single document
  .jsonl  one JSON document per line
  .txt    plain text: the first non-empty line is the title, the rest is the text

A document is a dict:  {"title": ..., "tags": [...], "question": ..., "answers": [...]}
Problems raise ValueError with a message that the web page shows to the user.
"""
import json

MAX_DOCS = 20_000


def parse_upload(filename, raw_bytes):
    """Return a list of document dicts parsed from the uploaded file."""
    name = (filename or "").lower()
    text = raw_bytes.decode("utf-8", errors="replace").lstrip("﻿")   # BOM + bad bytes
    if not text.strip():
        raise ValueError("The file is empty.")

    if name.endswith(".json"):
        docs = _parse_json(text)
    elif name.endswith(".jsonl"):
        docs = _parse_jsonl(text)
    elif name.endswith(".txt"):
        docs = [_parse_text(text)]
    else:
        raise ValueError("Unsupported file type. Please upload .json, .jsonl or .txt.")

    if len(docs) > MAX_DOCS:
        raise ValueError(f"Too many documents ({len(docs)}). The limit is {MAX_DOCS} per file.")
    for number, doc in enumerate(docs, start=1):
        if not isinstance(doc, dict):
            raise ValueError(f"Item {number} is not a JSON object like {{\"title\": ..., \"question\": ...}}.")
    return docs


def _parse_json(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        raise ValueError(f"Invalid JSON: {err.msg} (line {err.lineno}).")
    return data if isinstance(data, list) else [data]


def _parse_jsonl(text):
    docs = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            docs.append(json.loads(line))
        except json.JSONDecodeError:
            raise ValueError(f"Line {number} is not valid JSON.")
    return docs


def _parse_text(text):
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    if len(lines) < 2:
        raise ValueError("A text file needs a title on the first line and some text after it.")
    return {"title": lines[0], "tags": [], "question": " ".join(lines[1:]), "answers": []}
