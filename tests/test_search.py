import json
from pathlib import Path

import pytest

from labcompass.bm25 import BM25
from labcompass.fusion import reciprocal_rank_fusion
from labcompass.search import LabCompass
from labcompass.text import tokenize

ROOT = Path(__file__).resolve().parent.parent
DEMO = "I want to repair machine-checked proofs when software changes"


@pytest.fixture(scope="module")
def engine():
    return LabCompass(semantic=False)


def test_tokenize_stems_and_drops_stopwords():
    assert tokenize("I want to repair proofs when software changes") == ["repair", "proof", "softwar", "chang"]


def test_bm25_prefers_matching_document():
    bm = BM25([["proof", "repair"], ["network", "verification"], ["proof", "network"]])
    s = bm.scores(["proof", "repair"])
    assert s.argmax() == 0 and s[1] == 0


def test_rrf_rewards_agreement_and_breaks_ties_with_first_list():
    fused = [fid for fid, _ in reciprocal_rank_fusion([["a", "b", "c"], ["b", "a", "d"]])]
    assert fused[:2] == ["a", "b"]  # a and b tie; first list (BM25) decides
    assert set(fused) == {"a", "b", "c", "d"}


def test_demo_query_finds_talia_ringer_first(engine):
    assert engine.search(DEMO, k=5, method="bm25")[0] == "tringer"


def test_results_carry_traceable_evidence(engine):
    for r in engine.search_with_evidence(DEMO, k=5, method="bm25"):
        assert r["profile_url"].startswith("https://")
        assert r["evidence"]["best"]["url"], r["id"]


def test_every_record_is_sourced():
    data = json.loads((ROOT / "data" / "faculty.json").read_text())["faculty"]
    assert len(data) >= 5
    for f in data:
        assert f["profile_url"].startswith("https://siebelschool.illinois.edu/")
        for p in f["publications"]:
            assert p["title"] and (p["url"] or p["source"]), (f["id"], p)
        for item in f["research_interests"] + f["openalex_topics"] + f["biography"]:
            assert item["source"], f["id"]


def test_eval_queries_are_twelve_balanced():
    q = json.loads((ROOT / "eval" / "queries.json").read_text())["test"]
    assert len(q) == 12
    assert sorted(x["type"] for x in q).count("keyword") == 4
    assert sorted(x["type"] for x in q).count("plain") == 4
    assert sorted(x["type"] for x in q).count("abstract") == 4
