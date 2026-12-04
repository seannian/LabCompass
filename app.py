"""LabCompass web app.

    python app.py            # http://127.0.0.1:8000
    python app.py --bm25-only  # skip loading the embedding model
"""

from __future__ import annotations

import argparse

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from labcompass.gemini import extract_research_interests
from labcompass.resume import MAX_UPLOAD_BYTES, ResumeError, extract_resume
from labcompass.search import METHODS, LabCompass

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES + 64 * 1024
engine: LabCompass | None = None


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/browse")
def browse():
    return send_from_directory("static", "browse.html")


def _summary(f: dict) -> dict:
    """The fields the Browse page shows for one person."""
    interests = [i["text"] for i in f.get("research_interests") or []] or \
                [t["text"] for t in f.get("openalex_topics") or []]
    papers = f.get("publications") or []
    return {
        "id": f["id"], "name": f["name"], "title": f.get("title"), "area": f.get("area"),
        "profile_url": f["profile_url"], "interests": interests, "lab": f.get("lab"),
        "links": f.get("links", []), "contact": f.get("contact"),
        "latest_paper": papers[0] if papers else None,
    }


@app.get("/api/faculty")
def api_faculty():
    return jsonify({"faculty": [_summary(f) for f in engine.faculty]})


@app.get("/api/info")
def info():
    return jsonify({
        "n_faculty": len(engine.faculty),
        "areas": sorted({f["area"] for f in engine.faculty}),
        "methods": [m for m in METHODS if engine._semantic_enabled or m == "bm25"],
    })


@app.post("/api/resume")
def api_resume():
    try:
        upload = request.files.get("resume")
        if upload is None:
            return jsonify({"error": "Choose a résumé file to upload."}), 400
        data = upload.stream.read(MAX_UPLOAD_BYTES + 1)
        provider = request.form.get("provider", "local")
        if provider == "gemini":
            text = extract_research_interests(data, request.form.get("api_key", "").strip())
        elif provider == "local":
            text = extract_resume(data)
        else:
            return jsonify({"error": "Choose local or Gemini extraction."}), 400
    except RequestEntityTooLarge:
        return jsonify({"error": "Choose a file of 8 MB or less."}), 413
    except ResumeError as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"text": text}), 200, {"Cache-Control": "no-store"}


@app.route("/api/search", methods=["GET", "POST"])
def api_search():
    options = request.form if request.method == "POST" else request.args
    query = options.get("q", "").strip()
    method = options.get("method", "hybrid")
    try:
        k = min(max(int(options.get("k", 5)), 1), 20)
    except ValueError:
        return jsonify({"error": "k must be an integer"}), 400
    if not query:
        return jsonify({"error": "empty query"}), 400
    if method not in METHODS:
        return jsonify({"error": f"method must be one of {METHODS}"}), 400
    if method != "bm25" and not engine._semantic_enabled:
        return jsonify({"error": "semantic search is disabled (started with --bm25-only)"}), 400
    areas = options.getlist("area")
    unknown = sorted(set(areas) - {f["area"] for f in engine.faculty})
    if unknown:
        return jsonify({"error": f"unknown area(s): {unknown}"}), 400
    additional = list(dict.fromkeys(
        t.strip() for t in options.getlist("interest") if t.strip() and t.strip() != query
    ))
    if len(additional) > 2:
        return jsonify({"error": "enter up to three research interests"}), 400
    required = set(options.getlist("required"))
    mode = options.get("mode", "faculty")
    if mode not in ("faculty", "papers"):
        return jsonify({"error": "mode must be faculty or papers"}), 400
    if required - {query, *additional}:
        return jsonify({"error": "required interests must be part of the search"}), 400
    if additional or required or mode == "papers":
        interests = [(topic, topic in required) for topic in [query, *additional]]
        results = engine.search_interests(interests, k, method, areas, papers_only=mode == "papers")
    else:
        results = engine.search_with_evidence(query, k=k, method=method, areas=areas or None)
    return jsonify({"query": query, "method": method, "areas": areas, "results": results}), 200, {
        "Cache-Control": "no-store",
    }


def main() -> None:
    global engine
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--bm25-only", action="store_true", help="do not load the embedding model")
    ap.add_argument("--data", help="path to an alternate faculty dataset")
    args = ap.parse_args()
    options = {"data_path": args.data} if args.data else {}
    engine = LabCompass(semantic=not args.bm25_only, **options)
    if not args.bm25_only:
        engine.semantic  # load the model and passage embeddings before the first request
    print(f"LabCompass: {len(engine.faculty)} faculty loaded. Open http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
