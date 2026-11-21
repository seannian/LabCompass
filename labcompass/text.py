"""Tokenization shared by BM25 and evidence highlighting."""

from __future__ import annotations

import re

# A small English stopword list plus words that appear in nearly every faculty
# profile or applicant blurb and carry no topical signal.
STOPWORDS = frozenset("""
a about above after again against all also am an and any are as at be because been before being below between
both but by can could did do does doing down during each few for from further had has have having he her here
hers herself him himself his how i if in into is it its itself just me more most my myself no nor not now of
off on once only or other our ours ourselves out over own same she should so some such than that the their
theirs them themselves then there these they this those through to too under until up very was we were what
when where which while who whom why will with would you your yours yourself yourselves
want wants like interested interest interests research work working study studying use using used new
how via toward towards based approach approaches paper university illinois uiuc professor student students
phd applicant applying apply
""".split())

_TOKEN = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")


def stem(word: str) -> str:
    """A deliberately light suffix stripper (plural / -ing / -ed / -ies).

    Light stemming keeps evidence highlighting readable while still matching
    "proofs" to "proof" and "changes" to "change".
    """
    if len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("sses"):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[: -len(suffix)]
            if word[-1] == word[-2] and word[-1] not in "lsz":
                word = word[:-1]  # "mapping" -> "mapp" -> "map"
            break
    if word.endswith("e") and len(word) > 4:
        word = word[:-1]  # "change"/"changes"/"changed" -> "chang"
    return word


def tokenize(text: str, keep_stopwords: bool = False) -> list[str]:
    tokens = _TOKEN.findall(text.lower().replace("’", "'"))
    out = []
    for t in tokens:
        for part in t.split("-"):
            if not part or (not keep_stopwords and part in STOPWORDS):
                continue
            out.append(stem(part))
    return out
