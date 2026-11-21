"""Flag faculty records that most likely need a human look.

    python scripts/check_dataset.py            # summary + flagged records
    python scripts/check_dataset.py --json     # machine-readable flags

The flags are heuristics; they decide what a reviewer reads first, not what is wrong.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def flags_for(f: dict) -> list[str]:
    out = []
    surname = f["name"].split()[-1]
    if f["area"] == "Unassigned":
        out.append("no research area on profile")
    if not f.get("openalex_id"):
        out.append("no OpenAlex author matched")
    if len(f["publications"]) < 2:
        out.append(f"only {len(f['publications'])} recent paper(s)")
    if not f["research_interests"] and not f["biography"]:
        out.append("no interests or biography on profile (text comes from website/OpenAlex only)")
    if not f["research_interests"] and not f["biography"] and not f.get("homepage_summary"):
        out.append("almost no descriptive text")
    for p in f["publications"]:
        t = p["title"]
        if surname in t or re.search(r"\b[A-Z]\.\s?[A-Z]?\.?\s?[A-Z][a-z]+,", t):
            out.append(f"paper title looks like an author list: {t[:60]!r}")
        elif len(t.split()) < 4:
            out.append(f"very short paper title: {t!r}")
        if p.get("year") and not 2022 <= p["year"] <= 2027:
            out.append(f"odd paper year {p['year']}: {t[:50]!r}")
    home = (f.get("homepage_summary") or {}).get("text", "")
    if home and re.search(r"\b(PhD|MS|BS) 20\d\d\b|Postdoc|alumni|Office|Phone|news", home):
        out.append("website summary may not be a research description")
    c = (f.get("contact") or {}).get("instructions")
    if c and len(c["text"]) > 400:
        out.append("contact note is very long")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    faculty = json.loads((DATA / "faculty.json").read_text())["faculty"]
    flagged = {f["id"]: flags_for(f) for f in faculty}
    flagged = {k: v for k, v in flagged.items() if v}
    if args.json:
        print(json.dumps(flagged, indent=2))
        return
    kinds = Counter(re.sub(r":.*|\d+", "#", x) for v in flagged.values() for x in v)
    print(f"{len(faculty)} records, {len(flagged)} flagged")
    for k, n in kinds.most_common():
        print(f"  {n:3d}  {k}")
    for fid, v in flagged.items():
        print(f"- {fid}: " + "; ".join(v))


if __name__ == "__main__":
    main()
