"""Build the blinded judging sheet: pool each query's top-5 from BM25 and hybrid,
remove duplicate faculty, shuffle, and hide which system returned whom.

    python eval/make_pool.py      # writes eval/judgments.csv (only if it does not exist)

Judges fill in `relevant` (1 or 0) and `support_link` for every row. Mark a
person relevant when a stated interest or publication directly supports the
applicant's topic, and paste that interest/publication link. Put a short reason
in `notes`. A second teammate reviews rows marked `ambiguous` in `notes` and
writes their call in `second_reviewer`.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ["query_id", "query", "faculty_id", "name", "profile_url", "relevant", "support_link", "notes", "second_reviewer"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", nargs="+", default=["bm25", "hybrid"])
    ap.add_argument("--out", default=str(ROOT / "eval" / "judgments.csv"))
    ap.add_argument("--seed", type=int, default=410)
    ap.add_argument("--force", action="store_true", help="overwrite an existing judgments file")
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists() and not args.force:
        raise SystemExit(f"{out} exists; refusing to overwrite judgments (use --force)")

    queries = {q["id"]: q["text"] for q in json.loads((ROOT / "eval" / "queries.json").read_text())["test"]}
    faculty = {f["id"]: f for f in json.loads((ROOT / "data" / "faculty.json").read_text())["faculty"]}
    runs = [json.loads((ROOT / "eval" / "runs" / f"{s}.json").read_text())["rankings"] for s in args.systems]

    rng = random.Random(args.seed)
    rows = []
    for qid, text in queries.items():
        pool = sorted({r["id"] for run in runs for r in run[qid]})
        rng.shuffle(pool)  # order carries no information about which system ranked whom
        for fid in pool:
            rows.append({"query_id": qid, "query": text, "faculty_id": fid, "name": faculty[fid]["name"],
                         "profile_url": faculty[fid]["profile_url"], "relevant": "", "support_link": "",
                         "notes": "", "second_reviewer": ""})
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows ({len(queries)} queries) to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
