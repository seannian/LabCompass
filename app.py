"""LabCompass web app.

    python app.py            # http://127.0.0.1:8000
    python app.py --bm25-only  # skip loading the embedding model
"""

from __future__ import annotations

import argparse

from flask import Flask, jsonify, request, send_from_directory

from labcompass.search import METHODS, LabCompass

app = Flask(__name__, static_folder="static", static_url_path="/static")
engine: LabCompass | None = None


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/info")
def info():
    return jsonify({
        "n_faculty": len(engine.faculty),
        "areas": sorted({f["area"] for f in engine.faculty}),
        "methods": [m for m in METHODS if engine._semantic_enabled or m == "bm25"],
    })


@app.get("/api/search")
def api_search():
    query = (request.args.get("q") or "").strip()
    method = request.args.get("method", "hybrid")
    k = min(max(int(request.args.get("k", 5)), 1), 20)
    if not query:
        return jsonify({"error": "empty query"}), 400
    if method not in METHODS:
        return jsonify({"error": f"method must be one of {METHODS}"}), 400
    if method != "bm25" and not engine._semantic_enabled:
        return jsonify({"error": "semantic search is disabled (started with --bm25-only)"}), 400
    return jsonify({"query": query, "method": method, "results": engine.search_with_evidence(query, k=k, method=method)})


def main() -> None:
    global engine
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--bm25-only", action="store_true", help="do not load the embedding model")
    args = ap.parse_args()
    engine = LabCompass(semantic=not args.bm25_only)
    if not args.bm25_only:
        engine.semantic  # load the model and passage embeddings before the first request
    print(f"LabCompass: {len(engine.faculty)} faculty loaded. Open http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
