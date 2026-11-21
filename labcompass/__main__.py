"""Command-line search: python -m labcompass "your research interest" [--method hybrid]"""

import argparse
import textwrap

from .search import METHODS, LabCompass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("query")
    ap.add_argument("--method", choices=METHODS, default="hybrid")
    ap.add_argument("-k", type=int, default=5)
    args = ap.parse_args()
    engine = LabCompass(semantic=args.method != "bm25")
    for r in engine.search_with_evidence(args.query, k=args.k, method=args.method):
        ev = r["evidence"]["best"]
        print(f"{r['rank']}. {r['name']} ({r['area']})  score={r['score']}")
        if ev:
            print(textwrap.indent(textwrap.fill(f"{ev['label']}: {ev['text']}", 100), "     "))
            print(f"     source: {ev['url']}")
        print(f"     profile: {r['profile_url']}")


if __name__ == "__main__":
    main()
