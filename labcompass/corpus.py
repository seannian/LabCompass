"""Turn faculty records into searchable documents and evidence passages."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "faculty.json"


@dataclass(frozen=True)
class Passage:
    faculty_id: str
    kind: str  # interest | topic | paper | lab | bio | homepage
    text: str
    url: str | None  # link an applicant can open to check the claim
    year: int | None = None
    abstract: str | None = None
    abstract_source: str | None = None

    @property
    def searchable_text(self) -> str:
        return f"{self.text}\n{self.abstract}" if self.abstract else self.text

    @property
    def label(self) -> str:
        return {
            "interest": "Research interest (Illinois profile)",
            "topic": "Research topic (OpenAlex)",
            "paper": "Publication",
            "lab": "Lab description",
            "bio": "Biography (Illinois profile)",
            "homepage": "Personal / lab website",
        }[self.kind]


def load_faculty(path: str | Path = DEFAULT_DATA) -> list[dict]:
    data = json.loads(Path(path).read_text())
    return data["faculty"] if isinstance(data, dict) else data


def _chunks(text: str, max_words: int = 60) -> list[str]:
    """Split long prose into sentence groups so each evidence snippet stays short."""
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())
    chunks, cur = [], []
    for s in sentences:
        if cur and len(" ".join(cur + [s]).split()) > max_words:
            chunks.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        chunks.append(" ".join(cur))
    return [c for c in chunks if len(c.split()) >= 5]


def passages(rec: dict) -> list[Passage]:
    fid, profile = rec["id"], rec["profile_url"]
    out: list[Passage] = []
    for item in rec.get("research_interests", []):
        out.append(Passage(fid, "interest", item["text"], item.get("source") or profile))
    for item in rec.get("openalex_topics", []):
        out.append(Passage(fid, "topic", item["text"], item.get("source")))
    for p in rec.get("publications", []):
        out.append(Passage(fid, "paper", p["title"], p.get("url") or p.get("source"), p.get("year"),
                           p.get("abstract"), p.get("abstract_source")))
    lab = rec.get("lab")
    if lab and lab.get("description"):
        for chunk in _chunks(lab["description"]):
            out.append(Passage(fid, "lab", chunk, lab.get("url")))
    for item in rec.get("biography", []):
        for chunk in _chunks(item["text"]):
            out.append(Passage(fid, "bio", chunk, item.get("source") or profile))
    home = rec.get("homepage_summary")
    if home and home.get("text") and not (lab and lab.get("description") == home["text"]):
        for chunk in _chunks(home["text"]):
            out.append(Passage(fid, "homepage", chunk, home.get("source")))
    return out


def document_text(rec: dict) -> str:
    """The text BM25 indexes for one person: interests, lab/research descriptions, paper titles."""
    return "\n".join(p.text for p in passages(rec))
