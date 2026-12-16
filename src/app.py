"""
app.py - the TechSeek web server (Flask).

Run:   python src/app.py            then open  http://127.0.0.1:5000

URLs
  GET  /                  search page
  GET  /add               "add content" page
  GET  /api/search        ?q=...&page=1&semantic=0|1      -> JSON results
  GET  /api/suggest       ?q=...                          -> JSON autocomplete
  POST /api/add           JSON {title, tags, question, answers}  (manual form)
  POST /api/upload        multipart file (.json .jsonl .txt)     (background job)
  GET  /api/jobs/<id>     progress of an upload job
  GET  /api/stats         sizes, memory use, which features are switched on

The parts written by the other team members are PLUG-INS, imported only if
the file exists, so this server runs (with fewer features) while they are
still being written:
  autocomplete.py  class Autocomplete(lexicon)        .suggest(prefix, k)
  semantic.py      class SemanticExpander(lexicon)    .expand(word, k)
  dynamic_index.py class DynamicIndex(first_doc_id)   .add_document(doc) ...
  ingest.py        parse_upload(filename, raw_bytes) -> [doc, doc, ...]
"""
import importlib
import os
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, jsonify, render_template, request

import config
from search_engine import SearchEngine

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_FIELD_CHARS = 50_000
MAX_SUGGESTIONS = 5


def _optional(module_name, attr):
    """Return module.attr, or None if the module file does not exist yet."""
    try:
        return getattr(importlib.import_module(module_name), attr)
    except ModuleNotFoundError as err:
        if err.name != module_name:      # a real error INSIDE the module: show it
            raise
        return None


def memory_mb():
    """Memory used by this process in MB (for the 2 GB limit). Works on Linux and Windows."""
    try:
        with open("/proc/self/status") as f:          # Linux / Codespaces
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        pass
    try:
        import psutil                                 # Windows / macOS
        return round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
    except ImportError:
        return None


def build_components():
    """Load the engine and whichever plug-ins exist."""
    from search_engine import load_doc_meta
    from build_lexicon import load_lexicon

    lexicon = load_lexicon()
    doc_meta = load_doc_meta()
    parts = {"autocomplete": None, "semantic": None, "dynamic": None, "parse_upload": None, "docs": None}

    cls = _optional("autocomplete", "Autocomplete")
    if cls:
        parts["autocomplete"] = cls(lexicon)
    cls = _optional("semantic", "SemanticExpander")
    if cls:
        try:
            parts["semantic"] = cls(lexicon)
        except FileNotFoundError as err:          # embeddings not built on this machine
            print("Semantic search is OFF:", err)
    cls = _optional("dynamic_index", "DynamicIndex")
    if cls:
        parts["dynamic"] = cls(first_doc_id=max(doc_meta, default=-1) + 1)
    parts["parse_upload"] = _optional("ingest", "parse_upload")
    from doc_store import load_doc_store
    parts["docs"] = load_doc_store()          # None if data/docs.jsonl is not on this machine

    engine = SearchEngine(lexicon=lexicon, doc_meta=doc_meta,
                          semantic=parts["semantic"], dynamic=parts["dynamic"])
    return engine, parts


def create_app(engine=None, autocomplete=None, dynamic=None, parse_upload=None, store=None):
    """Build the Flask app. Tests pass fakes; `python src/app.py` loads real data."""
    if engine is None:
        engine, parts = build_components()
        autocomplete = parts["autocomplete"]
        dynamic = parts["dynamic"]
        parse_upload = parts["parse_upload"]
        store = parts["docs"]

    app = Flask(__name__, template_folder=str(WEB_DIR / "templates"),
                static_folder=str(WEB_DIR / "static"))
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    jobs = {}
    jobs_lock = threading.Lock()

    def features():
        return {"autocomplete": autocomplete is not None,
                "semantic": engine.semantic is not None,
                "add": dynamic is not None,
                "upload": dynamic is not None and parse_upload is not None}

    # ---------------------------------------------------------------- pages
    @app.get("/")
    def home():
        return render_template("index.html", features=features())

    @app.get("/add")
    def add_page():
        return render_template("add.html", features=features())

    # ---------------------------------------------------------------- search
    @app.get("/api/search")
    def api_search():
        q = request.args.get("q", "")[:300]
        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            page = 1
        use_semantic = request.args.get("semantic") in ("1", "true", "on")
        return jsonify(engine.search(q, page=page, use_semantic=use_semantic))

    @app.get("/api/suggest")
    def api_suggest():
        q = request.args.get("q", "").lower()[:100]
        if autocomplete is None or not q or q.endswith(" "):
            return jsonify({"suggestions": []})
        head, _, last = q.rpartition(" ")
        started = time.perf_counter()
        words = autocomplete.suggest(last, MAX_SUGGESTIONS)[:MAX_SUGGESTIONS]
        prefix = head + " " if head else ""
        return jsonify({"suggestions": [prefix + w for w in words],
                        "took_ms": round((time.perf_counter() - started) * 1000, 2)})

    # ---------------------------------------------------------------- adding content
    @app.post("/api/add")
    def api_add():
        if dynamic is None:
            return jsonify({"error": "Adding documents is not available yet."}), 503
        data = request.get_json(silent=True) or {}
        doc, error = clean_document(data)
        if error:
            return jsonify({"error": error}), 400
        started = time.perf_counter()
        doc_id = dynamic.add_document(doc)
        return jsonify({"ok": True, "doc_id": doc_id,
                        "indexed_in_ms": round((time.perf_counter() - started) * 1000, 2)})

    @app.post("/api/upload")
    def api_upload():
        if dynamic is None or parse_upload is None:
            return jsonify({"error": "File upload is not available yet."}), 503
        file = request.files.get("file")
        if file is None or not file.filename:
            return jsonify({"error": "Choose a file first."}), 400
        raw = file.read()
        job_id = uuid.uuid4().hex[:10]
        with jobs_lock:
            jobs[job_id] = {"state": "running", "added": 0, "total": 0,
                            "error": None, "took_ms": None, "filename": file.filename}

        def work():
            started = time.perf_counter()
            try:
                docs = parse_upload(file.filename, raw)
                with jobs_lock:
                    jobs[job_id]["total"] = len(docs)
                for doc in docs:
                    clean, error = clean_document(doc)
                    if error is None:
                        dynamic.add_document(clean)
                    with jobs_lock:
                        jobs[job_id]["added"] += 1 if error is None else 0
                state, err = "done", None
            except Exception as exc:                      # shown to the user, not hidden
                state, err = "failed", str(exc)
            with jobs_lock:
                jobs[job_id].update(state=state, error=err,
                                    took_ms=round((time.perf_counter() - started) * 1000))

        threading.Thread(target=work, daemon=True).start()   # search keeps working meanwhile
        return jsonify({"job_id": job_id}), 202

    @app.get("/api/jobs/<job_id>")
    def api_job(job_id):
        with jobs_lock:
            job = dict(jobs.get(job_id) or {})
        if not job:
            return jsonify({"error": "Unknown job."}), 404
        return jsonify(job)

    # ---------------------------------------------------------------- one document
    def load_document(doc_id):
        """Full text if we have it, else just the title/snippet from the index."""
        meta = engine.doc_meta.get(doc_id) or (dynamic.meta(doc_id) if dynamic else None)
        if meta is None:
            return None
        from search_engine import source_url
        is_base = doc_id in engine.doc_meta
        full = store.get(doc_id) if store else None
        if full is None and dynamic is not None and hasattr(dynamic, "get_document"):
            full = dynamic.get_document(doc_id)
        answers = list(full.get("answers", [])) if full else []
        return {
            "doc_id": doc_id,
            "title": meta.get("title", ""),
            "tags": meta.get("tags", []),
            "votes": meta.get("score", 0),
            "views": meta.get("views", 0),
            "answer_count": meta.get("answer_count", len(answers)),
            "created": str(meta.get("created", ""))[:10],
            "question": (full.get("question") if full else None) or meta.get("snippet", ""),
            "answers": answers,
            "full_text": full is not None,
            "url": source_url(doc_id) if is_base else None,
        }

    @app.get("/doc/<int:doc_id>")
    def doc_page(doc_id):
        doc = load_document(doc_id)
        if doc is None:
            return render_template("doc.html", doc=None, features=features()), 404
        return render_template("doc.html", doc=doc, features=features())

    @app.get("/api/doc/<int:doc_id>")
    def api_doc(doc_id):
        doc = load_document(doc_id)
        if doc is None:
            return jsonify({"error": "no such document"}), 404
        return jsonify(doc)

    # ---------------------------------------------------------------- misc
    @app.get("/api/stats")
    def api_stats():
        return jsonify({"documents": engine.num_docs,
                        "added_documents": engine.num_docs - len(engine.doc_meta),
                        "vocabulary": len(engine.lexicon),
                        "memory_mb": memory_mb(),
                        "features": features()})

    @app.get("/health")
    def health():
        return "ok"

    @app.errorhandler(413)
    def too_big(_):
        return jsonify({"error": f"File too large (max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."}), 413

    return app


def clean_document(data):
    """Check and normalise a document dict. Returns (doc, error_message)."""
    if not isinstance(data, dict):
        return None, "A document must be a JSON object."
    title = str(data.get("title", "")).strip()
    question = str(data.get("question", data.get("body", ""))).strip()
    if not title:
        return None, "Title is required."
    if not question:
        return None, "Question text is required."
    tags = data.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.replace(",", " ").split()]
    answers = data.get("answers", [])
    if isinstance(answers, str):
        answers = [answers]
    doc = {
        "title": title[:300],
        "tags": [str(t).strip().lower() for t in tags if str(t).strip()][:10],
        "question": question[:MAX_FIELD_CHARS],
        "answers": [str(a)[:MAX_FIELD_CHARS] for a in answers if str(a).strip()][:5],
    }
    return doc, None


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "127.0.0.1")
    print("Loading index ... (first start takes a few seconds)")
    create_app().run(host=host, port=port, threaded=True)
