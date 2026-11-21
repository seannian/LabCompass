"""Write data/selection.json for every research-track faculty member in the department.

Teaching and clinical faculty are skipped: their profiles rarely describe research
an applicant could join. Each person is filed under the first research area on their
Illinois profile; people with no listed area go under "Unassigned" until a reviewer
sets one in data/overrides.json. People already in the selection keep their area.

    python scripts/build_dataset.py --list-all   # refresh data/directory_summary.json
    python scripts/make_selection.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
NON_RESEARCH = re.compile(r"^(Severns )?Teaching|^Clinical|^Senior Lecturer|^Lecturer", re.I)

# Fold one-off area labels into the Siebel School's main research areas.
CANONICAL = {
    "Parallel / High-Performance Computing": "Compilers, Architecture, and Parallel Computing",
    "Parallel Systems": "Compilers, Architecture, and Parallel Computing",
    "Computer Architecture": "Compilers, Architecture, and Parallel Computing",
    "Computer System Architecture": "Compilers, Architecture, and Parallel Computing",
    "Compilers": "Compilers, Architecture, and Parallel Computing",
    "Operating Systems": "Systems and Networking",
    "File Systems": "Systems and Networking",
    "Sensors": "Systems and Networking",
    "Graphics": "Interactive Computing",
}


def main() -> None:
    rows = json.loads((DATA / "directory_summary.json").read_text())
    old = json.loads((DATA / "selection.json").read_text())
    current = {fid: area for area, ids in old["areas"].items() for fid in ids}

    areas: dict[str, list[str]] = {}
    skipped = []
    for r in rows:
        if NON_RESEARCH.search(r["title"] or ""):
            skipped.append(r["id"])
            continue
        area = current.get(r["id"]) or (CANONICAL.get(r["areas"][0], r["areas"][0]) if r["areas"] else "Unassigned")
        areas.setdefault(area, []).append(r["id"])

    selection = {
        "comment": old["comment"],
        "starter": old["starter"],
        "skipped_non_research": sorted(skipped),
        "areas": {a: sorted(ids) for a, ids in sorted(areas.items(), key=lambda kv: (kv[0] == "Unassigned", kv[0]))},
    }
    (DATA / "selection.json").write_text(json.dumps(selection, indent=2) + "\n")
    print(f"{sum(len(v) for v in areas.values())} research faculty, {len(skipped)} teaching/clinical skipped")
    for a, ids in selection["areas"].items():
        print(f"  {len(ids):3d}  {a}")


if __name__ == "__main__":
    main()
