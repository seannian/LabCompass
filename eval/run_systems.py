"""Save both systems' top-k rankings for every query so the comparison is reproducible.

    python eval/run_systems.py            # writes eval/runs/bm25.json and eval/runs/hybrid.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from labcompass.search import LabCompass  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default=str(ROOT / "eval" / "queries.json"))
    ap.add_argument("--split", default="test", choices=["test", "dev"])
    ap.add_argument("-k", type=int, default=5)
    args = ap.parse_args()

    queries = json.loads(Path(args.queries).read_text())[args.split]
    engine = LabCompass()
    for method in ("bm25", "hybrid", "semantic"):
        run = {}
        for q in queries:
            results = engine.search_with_evidence(q["text"], k=args.k, method=method)
            run[q["id"]] = [{"rank": r["rank"], "id": r["id"], "name": r["name"], "score": r["score"],
                             "evidence": r["evidence"]["best"]["text"] if r["evidence"]["best"] else None}
                            for r in results]
        out = ROOT / "eval" / "runs" / f"{method}{'' if args.split == 'test' else '_dev'}.json"
        out.write_text(json.dumps({"method": method, "k": args.k, "split": args.split, "rankings": run}, indent=2) + "\n")
        print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
