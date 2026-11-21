"""Score precision@5 for each system from the completed judgments.

    python eval/score.py                    # table of per-query P@5 and the mean
    python eval/score.py --markdown         # same, as a Markdown table for the README
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def precision_at_k(ranked: list[str], relevant: set[str], k: int = 5) -> float:
    return sum(1 for fid in ranked[:k] if fid in relevant) / k


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", nargs="+", default=["bm25", "hybrid"])
    ap.add_argument("--judgments", default=str(ROOT / "eval" / "judgments.csv"))
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--markdown", action="store_true")
    args = ap.parse_args()

    relevant: dict[str, set[str]] = {}
    unjudged = []
    with open(args.judgments) as fh:
        for row in csv.DictReader(fh):
            label = (row.get("second_reviewer") or row["relevant"]).strip()
            if label not in {"0", "1"}:
                unjudged.append(f"{row['query_id']}:{row['faculty_id']}")
                continue
            relevant.setdefault(row["query_id"], set())
            if label == "1":
                relevant[row["query_id"]].add(row["faculty_id"])
    if unjudged:
        raise SystemExit(f"{len(unjudged)} pooled rows are not judged yet, e.g. {unjudged[:5]}")

    runs = {s: json.loads((ROOT / "eval" / "runs" / f"{s}.json").read_text())["rankings"] for s in args.systems}
    qids = list(next(iter(runs.values())).keys())
    table = {s: {q: precision_at_k([r["id"] for r in runs[s][q]], relevant.get(q, set()), args.k) for q in qids}
             for s in args.systems}

    if args.markdown:
        print("| Query | " + " | ".join(f"{s} P@{args.k}" for s in args.systems) + " |")
        print("|---|" + "---|" * len(args.systems))
        for q in qids:
            print(f"| {q} | " + " | ".join(f"{table[s][q]:.2f}" for s in args.systems) + " |")
        print("| **Mean** | " + " | ".join(f"**{sum(table[s].values()) / len(qids):.3f}**" for s in args.systems) + " |")
    else:
        print(f"{'query':8s}" + "".join(f"{s:>10s}" for s in args.systems))
        for q in qids:
            print(f"{q:8s}" + "".join(f"{table[s][q]:10.2f}" for s in args.systems))
        print(f"{'mean':8s}" + "".join(f"{sum(table[s].values()) / len(qids):10.3f}" for s in args.systems))


if __name__ == "__main__":
    main()
