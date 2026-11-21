"""Validate reviewers' proposed corrections and merge them into data/overrides.json.

    python scripts/merge_reviews.py review/overrides_batch*.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
AREAS = {
    "Artificial Intelligence", "Bioinformatics and Computational Biology",
    "Compilers, Architecture, and Parallel Computing", "Computers and Education", "Data and Information Systems",
    "Interactive Computing", "Programming Languages / Formal Methods / Software Engineering", "Scientific Computing",
    "Security and Privacy", "Systems and Networking", "Theory and Algorithms",
}
FIELDS = {"area", "exclude_titles", "openalex_id", "publications", "homepage_summary", "research_interests",
          "lab", "contact", "openalex_topics", "reason"}


def problems(fid: str, ov: dict) -> list[str]:
    out = [f"unknown field {k}" for k in ov if k not in FIELDS]
    if "reason" not in ov:
        out.append("missing reason")
    if "area" in ov and ov["area"] not in AREAS:
        out.append(f"bad area {ov['area']!r}")
    if "openalex_id" in ov and ov["openalex_id"] != "none" and not str(ov["openalex_id"]).startswith("https://openalex.org/A"):
        out.append("bad openalex_id")
    for p in ov.get("publications") or []:
        if not (p.get("title") and p.get("source")):
            out.append("publication without title/source")
    for item in ov.get("research_interests") or []:
        if not item.get("source"):
            out.append("interest without source")
    hs = ov.get("homepage_summary")
    if hs and not hs.get("source"):
        out.append("homepage_summary without source")
    ins = (ov.get("contact") or {}).get("instructions")
    if ins and not ins.get("url"):
        out.append("contact instructions without url")
    return out


def main() -> None:
    path = DATA / "overrides.json"
    current = json.loads(path.read_text())
    merged = current["overrides"]
    unresolved = {}
    for f in sys.argv[1:]:
        review = json.loads(Path(f).read_text())
        for fid, ov in review.get("overrides", {}).items():
            bad = problems(fid, ov)
            if bad:
                print(f"REJECTED {fid}: {bad}")
                continue
            merged[fid] = {**merged.get(fid, {}), **ov}
        unresolved.update(review.get("unresolved", {}))
    current["overrides"] = dict(sorted(merged.items()))
    current["unresolved"] = dict(sorted({**current.get("unresolved", {}), **unresolved}.items()))
    path.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(merged)} overrides, {len(unresolved)} unresolved notes")


if __name__ == "__main__":
    main()
