"""Build data/faculty.json from public Illinois Siebel School faculty profiles.

Every field in the output records the URL it came from, so each claim shown to
an applicant can be traced back to a source page.

Usage:
    python scripts/build_dataset.py                 # use data/selection.json
    python scripts/build_dataset.py --list-all      # print every department netid + areas

Profiles are cached in data/cache/ so repeated runs do not re-fetch pages.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = DATA / "cache"
BASE = "https://siebelschool.illinois.edu"
DIRECTORY_URL = f"{BASE}/about/people/all-faculty/department-faculty"
PROFILE_URL = f"{BASE}/about/people/department-faculty/{{netid}}"
UA = "LabCompass course project (UIUC CS text retrieval; contact via GitHub repo)"

PUB_SECTIONS = (
    "Selected Articles in Journals",
    "Articles in Conference Proceedings",
    "Selected Articles in Conference Proceedings",
    "Monographs",
    "Books Authored or Co-Authored (Original Editions)",
    "Book Contributions",
    "Selected Publications",
    "Publications",
    "Other Publications",
)
CONTACT_WORDS = re.compile(
    r"prospective|join (us|the lab|my|our)|openings|apply|for students|new students|hiring",
    re.I,
)
LAB_WORDS = re.compile(r"\b(lab|laboratory|group|center|centre)\b", re.I)


def fetch(url: str, cache_name: str | None = None, delay: float = 0.5) -> str:
    if cache_name:
        path = CACHE / cache_name
        if path.exists():
            return path.read_text()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    time.sleep(delay)
    if cache_name:
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / cache_name).write_text(body)
    return body


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def section_list(soup: BeautifulSoup, heading: str):
    """Return the <ul> that follows an <h2> with this exact heading, or None."""
    for h2 in soup.find_all("h2"):
        if clean(h2.get_text()) == heading:
            sib = h2.find_next_sibling()
            if sib is not None and sib.name == "ul":
                return sib
    return None


def parse_publication(li, source_url: str, surname: str = "") -> dict | None:
    text = clean(li.get_text(" "))
    text = re.sub(r"\s+([,.])", r"\1", text)
    # Titles are usually quoted; otherwise they are the sentence right after the author list.
    m = re.search(r"\u201c(.+)\u201d", text) or re.search(r"\"(.+?)[,.]?\"", text)
    if m:
        title = m.group(1).strip().strip("\"\u201c\u201d").rstrip(",.")
    else:
        parts = [p.strip() for p in re.split(r"(?<!\b[A-Z])(?<!\b[A-Z]\.[A-Z])\.+\s+", text) if p.strip()]
        # The title is the first early segment that is not the author list.
        cands = [p for p in parts[:3] if len(p.split()) >= 3 and (not surname or surname not in p)]
        title = cands[0] if cands else (parts[1] if len(parts) > 1 else parts[0])
    # Ignore years inside page ranges or volume numbers such as "37(6):2010-2024".
    years = [int(y) for y in re.findall(r"(?<![\d:\-])(19[89]\d|20[0-4]\d)(?![\d\-])", text)]
    year = max(years) if years else None
    a = li.find("a", href=True)
    link = a["href"] if a else None
    if link and link.startswith("/"):
        link = BASE + link
    if len(title) < 8:
        return None
    return {
        "title": title,
        "year": year,
        "venue_citation": text,
        "url": link,
        "source": source_url,
    }


def parse_profile(netid: str, page: str) -> dict:
    url = PROFILE_URL.format(netid=netid)
    soup = BeautifulSoup(page, "html.parser")
    prof = soup.find("div", class_="directory-profile")
    if prof is None:
        raise ValueError(f"no profile body for {netid}")

    name = clean(prof.find("figcaption").find(string=True, recursive=False) or "") if prof.find("figcaption") else ""
    if not name:
        name = clean(soup.title.get_text()).split("|")[0].strip()
    title_el = prof.select_one(".role.primary .title") or prof.select_one(".role .title")
    email_el = prof.select_one(".role.primary .email a") or prof.select_one(".role .email a")

    links = []
    ul = section_list(prof, "For More Information")
    if ul:
        for a in ul.find_all("a", href=True):
            links.append({"text": clean(a.get_text()), "url": a["href"]})

    interests = []
    ul = section_list(prof, "Research Interests")
    if ul:
        interests = [clean(li.get_text()) for li in ul.find_all("li") if clean(li.get_text())]

    areas = []
    ul = section_list(prof, "Research Areas")
    if ul:
        areas = [clean(li.get_text()) for li in ul.find_all("li") if clean(li.get_text())]

    bio = []
    for h2 in prof.find_all("h2"):
        if clean(h2.get_text()) == "Biography":
            for sib in h2.find_next_siblings():
                if sib.name != "p":
                    break
                t = clean(sib.get_text(" "))
                if t:
                    bio.append(t)
            break

    pubs = []
    seen = set()
    for heading in PUB_SECTIONS:
        ul = section_list(prof, heading)
        if not ul:
            continue
        for li in ul.find_all("li", recursive=False):
            p = parse_publication(li, url, surname=name.split()[-1] if name else "")
            if p and p["title"].lower() not in seen:
                seen.add(p["title"].lower())
                pubs.append(p)
    pubs.sort(key=lambda p: (p["year"] or 0), reverse=True)

    lab = None
    for link in links:
        if LAB_WORDS.search(link["text"]):
            lab = {"name": link["text"], "url": link["url"], "description": None, "source": url}
            break

    return {
        "id": netid,
        "name": name,
        "title": clean(title_el.get_text()) if title_el else None,
        "profile_url": url,
        "email": clean(email_el.get_text()) if email_el else None,
        "links": links,
        "research_interests": interests,
        "research_areas": areas,
        "biography": bio,
        "lab": lab,
        "publications": pubs,
    }


def site_cache_name(prefix: str, url: str) -> str:
    return f"{prefix}_{hashlib.sha1(url.encode()).hexdigest()[:12]}.html"


def personal_sites(record: dict) -> list[str]:
    skip = ("github.com", "scholar.google", "linkedin", "twitter.com", "x.com", "dblp.org")
    return [l["url"] for l in record["links"] if l["url"].startswith("http") and not any(s in l["url"] for s in skip)]


def get_site(url: str) -> BeautifulSoup | None:
    try:
        return BeautifulSoup(fetch(url, cache_name=site_cache_name("site", url)), "html.parser")
    except Exception:  # noqa: BLE001
        return None


RESEARCHY = re.compile(r"\b(my|our) (current |main )?(research|group|lab|work)\b|research (interests?|focus|uses|area)|"
                       r"\b(i|we) (work on|study|build|develop|design|investigate)\b|\b(lab|group) (studies|focuses|confronts|works)|"
                       r"main focus|working on|in cryptography|research directions", re.I)
JUNK = re.compile(r"cookie|copyright|javascript|©|office:|phone:|e-?mail:|postdoctoral fellow|teaching (spring|fall)|"
                  r"prospective|source code|\bnews\b|seminar|this course", re.I)


def _trim_sentences(text: str, limit: int) -> str:
    """Cut long text at the last sentence end before `limit`, never mid-sentence."""
    if len(text) <= limit:
        return text
    cut = max(text.rfind(". ", 0, limit), text.rfind("? ", 0, limit), text.rfind("! ", 0, limit))
    return text[: cut + 1] if cut > limit // 3 else text[:limit].rsplit(" ", 1)[0] + "…"


def first_paragraph(soup: BeautifulSoup, min_len: int = 120) -> str | None:
    meta = soup.find("meta", attrs={"name": "description"})
    for p in soup.find_all(["p", "li", "div"]):
        if p.name == "div" and p.find(["p", "div", "ul"]):
            continue
        t = clean(p.get_text(" "))
        if len(t) >= min_len and RESEARCHY.search(t) and not JUNK.search(t):
            return _trim_sentences(t, 1200)
    if meta and meta.get("content") and len(meta["content"]) >= 60:
        return clean(meta["content"])
    return None


def find_contact_instructions(record: dict) -> dict | None:
    """Look on the faculty member's own website for a prospective-student page or note."""
    for u in personal_sites(record):
        soup = get_site(u)
        if soup is None:
            continue
        body = clean(soup.get_text(" "))
        m = re.search(r"((?:(?:Note|Information|Info|A note) (?:to|for) |For )?\bprospective (?:(?:PhD |graduate |MS )?students?|applicants?|PhD)"
                      r"(?:[^.]|\.(?=[A-Za-z]))*\.(?:(?:[^.]|\.(?=[A-Za-z])){0,250}\.)?)", body, re.I)
        if m:
            return {"text": m.group(1).strip(), "url": u, "source": u}
        for a in soup.find_all("a", href=True):
            text = clean(a.get_text())
            if text and len(text) < 80 and re.search(r"prospective|join|openings", text, re.I):
                return {"text": text, "url": urllib.parse.urljoin(u, a["href"]), "source": u}
    return None


def homepage_summary(record: dict) -> dict | None:
    for u in personal_sites(record):
        soup = get_site(u)
        if soup is None:
            continue
        t = first_paragraph(soup)
        if t:
            return {"text": t, "source": u}
    return None


def lab_description(lab: dict) -> str | None:
    soup = get_site(lab["url"])
    return first_paragraph(soup, min_len=80) if soup else None


# ---------------------------------------------------------------- OpenAlex
OPENALEX = "https://api.openalex.org"
UIUC_OPENALEX_ID = "I157725225"
SKIP_TITLE = re.compile(r"\bartifact\b|workshop on|^proceedings|^front matter|^preface|^correction", re.I)
BAD_WORK_TYPES = {"paratext", "erratum", "editorial", "retraction", "peer-review", "other", "dataset"}


def openalex(path: str, params: dict, cache_name: str) -> dict:
    url = f"{OPENALEX}/{path}?{urllib.parse.urlencode(params)}"
    return json.loads(fetch(url, cache_name=cache_name, delay=0.2))


def _name_key(name: str) -> tuple[str, str] | None:
    """(first, last) name tokens with accents, punctuation and hyphens removed."""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    name = re.sub(r"[\u2010-\u2015-]", "", name)
    tokens = [t for t in re.findall(r"[a-z]+", name) if len(t) > 1]
    return (tokens[0], tokens[-1]) if len(tokens) >= 2 else None


_INDEX: dict | None = None
CS_FIELDS = {"Computer Science", "Engineering", "Mathematics", "Decision Sciences"}


def uiuc_author_index() -> dict:
    """Every OpenAlex author whose last known institution is UIUC, keyed by (first, last) name.

    Listing with a filter costs a tenth of a name search, so downloading the
    whole UIUC list once (about 80 pages) is far cheaper than searching each name.
    Without an API key OpenAlex serves at most 10,000 results per query, so the
    list is fetched in works-count ranges that each stay under that cap.
    """
    global _INDEX
    if _INDEX is not None:
        return _INDEX
    index: dict = {}
    for wc in ("10-25", "26-40", ">40"):
        page = 1
        while True:
            res = openalex("authors", {"filter": f"last_known_institutions.id:{UIUC_OPENALEX_ID},works_count:{wc}",
                                       "per_page": 200, "page": page,
                                       "select": "id,display_name,display_name_alternatives,works_count,topics"},
                           cache_name=f"oa_uiuc_authors_{wc.replace('>', 'gt')}_p{page:03d}.json")
            results = res.get("results", [])
            for a in results:
                for alt in {a["display_name"], *(a.get("display_name_alternatives") or [])}:
                    key = _name_key(alt)
                    if key:
                        index.setdefault(key, {})[a["id"]] = a
            if len(results) < 200 or page * 200 >= 10000:
                break
            page += 1
    _INDEX = {k: list(v.values()) for k, v in index.items()}
    return _INDEX


def _cs_share(author: dict) -> float:
    topics = author.get("topics") or []
    total = sum(t.get("count", 0) for t in topics) or 1
    return sum(t.get("count", 0) for t in topics if (t.get("field") or {}).get("display_name") in CS_FIELDS) / total


def openalex_author(name: str, netid: str, pinned_id: str | None = None) -> dict | None:
    if pinned_id:  # set by a human reviewer in data/overrides.json
        short = pinned_id.rsplit("/", 1)[-1]
        return openalex(f"authors/{short}", {"select": "id,display_name,works_count,topics"},
                        cache_name=f"oa_author_pinned_{short}.json")
    candidates = uiuc_author_index().get(_name_key(name) or ("", ""), [])
    if candidates:
        # Several UIUC people can share a name; prefer the one who publishes in computing.
        return max(candidates, key=lambda a: (_cs_share(a) >= 0.5, a.get("works_count", 0)))
    # Fall back to a (more expensive) name search, e.g. when the profile name differs from OpenAlex's.
    for flt in (f"last_known_institutions.id:{UIUC_OPENALEX_ID}", f"affiliations.institution.id:{UIUC_OPENALEX_ID}"):
        res = openalex("authors", {"search": name, "filter": flt, "per_page": 5,
                                   "select": "id,display_name,works_count,topics"},
                       cache_name=f"oa_author_{netid}_{flt.split('.')[0]}.json")
        results = sorted(res.get("results", []), key=lambda a: (_cs_share(a) >= 0.5, a.get("works_count", 0)), reverse=True)
        if results:
            return results[0]
    return None


def openalex_recent_works(author_id: str, netid: str, n: int = 8, abstracts: bool = False) -> list[dict]:
    short = author_id.rsplit("/", 1)[-1]
    # Requiring a UIUC affiliation on each work guards against OpenAlex merging
    # different people who share a common name into one author profile.
    fields = "id,title,publication_year,doi,type,primary_location,authorships"
    if abstracts:
        fields += ",abstract_inverted_index"
    cache_suffix = "_abstracts" if abstracts else ""
    res = openalex("works", {"filter": f"author.id:{short},institutions.id:{UIUC_OPENALEX_ID},"
                                       "from_publication_date:2022-01-01",
                             "sort": "publication_date:desc", "per_page": 25,
                             "select": fields},
                   cache_name=f"oa_works_uiuc_{short}{cache_suffix}.json")
    works, seen = [], set()
    for w in res.get("results", []):
        title = clean(w.get("title") or "")
        if len(title) < 20 or w.get("type") in BAD_WORK_TYPES or title.lower() in seen or SKIP_TITLE.search(title):
            continue
        mine = [a for a in w.get("authorships", []) if (a.get("author") or {}).get("id") == author_id]
        if not any(i.get("id", "").endswith(UIUC_OPENALEX_ID) for a in mine for i in a.get("institutions", [])):
            continue
        seen.add(title.lower())
        loc = (w.get("primary_location") or {})
        venue = ((loc.get("source") or {}).get("display_name")) or None
        works.append({
            "title": title,
            "year": w.get("publication_year"),
            "venue_citation": venue,
            "url": w.get("doi") or loc.get("landing_page_url") or w["id"],
            "source": w["id"],
        })
        inverted = w.get("abstract_inverted_index")
        if abstracts and inverted:
            tokens = sorted((position, word) for word, positions in inverted.items() for position in positions)
            works[-1]["abstract"] = " ".join(word for _, word in tokens)
            works[-1]["abstract_source"] = w["id"]
        if len(works) >= n:
            break
    return works


def build_record(netid: str, area: str, starter: bool, n_papers: int, override: dict | None = None,
                 abstracts: bool = False) -> dict:
    override = override or {}
    excluded = [t.lower() for t in override.get("exclude_titles", [])]
    rec = parse_profile(netid, fetch(PROFILE_URL.format(netid=netid), cache_name=f"profile_{netid}.html"))
    rec["area"] = area
    rec["starter"] = starter
    rec["biography"] = [{"text": t, "source": rec["profile_url"]} for t in rec["biography"]]
    rec["research_interests"] = [{"text": t, "source": rec["profile_url"]} for t in rec["research_interests"]]

    # Papers: recent papers listed on the Illinois profile first, then OpenAlex.
    def keep(p: dict) -> bool:
        return not any(x in p["title"].lower() for x in excluded)

    papers = [p for p in rec["publications"] if (p["year"] or 0) >= 2022 and keep(p)]
    author = None if override.get("openalex_id") == "none" else openalex_author(rec["name"], netid, override.get("openalex_id"))
    rec["openalex_id"] = author["id"] if author else None
    if author and (len(papers) < n_papers or abstracts):
        have = {p["title"].lower() for p in papers}
        works = openalex_recent_works(author["id"], netid, n=max(8, n_papers), abstracts=abstracts)
        by_title = {w["title"].lower(): w for w in works if "abstract" in w}
        for paper in papers:
            work = by_title.get(paper["title"].lower())
            if work:
                paper.update(abstract=work["abstract"], abstract_source=work["abstract_source"])
        if len(papers) < n_papers:
            papers += [w for w in works if w["title"].lower() not in have and keep(w)]
    papers.sort(key=lambda p: p["year"] or 0, reverse=True)
    rec["publications"] = papers[:n_papers]

    # Topics: OpenAlex's per-author topics are used only when the profile lists no interests.
    rec["openalex_topics"] = []
    if author and not rec["research_interests"] and not rec["biography"]:
        rec["openalex_topics"] = [{"text": t["display_name"], "source": author["id"]}
                                  for t in (author.get("topics") or [])[:6]]

    rec["homepage_summary"] = homepage_summary(rec)
    if rec["lab"]:
        rec["lab"]["description"] = lab_description(rec["lab"])
        rec["lab"]["source"] = rec["lab"]["url"] if rec["lab"]["description"] else rec["profile_url"]
    rec["contact"] = {
        "email": rec["email"],
        "email_source": rec["profile_url"] if rec["email"] else None,
        "instructions": find_contact_instructions(rec),
    }
    rec.pop("email")
    return rec


def list_directory() -> list[str]:
    page = fetch(DIRECTORY_URL, cache_name="directory.html")
    return sorted(set(re.findall(r'href="/about/people/department-faculty/([a-z0-9-]+)"', page)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-all", action="store_true", help="summarize every department profile")
    ap.add_argument("--selection", default=str(DATA / "selection.json"))
    ap.add_argument("--out", default=str(DATA / "faculty.json"))
    ap.add_argument("--papers", type=int, default=3, help="recent papers to keep per person")
    ap.add_argument("--abstracts", action="store_true", help="include available OpenAlex abstracts")
    ap.add_argument("--starter-only", action="store_true", help="only build the five starter profiles")
    args = ap.parse_args()

    if args.list_all:
        rows = []
        for netid in list_directory():
            try:
                rec = parse_profile(netid, fetch(PROFILE_URL.format(netid=netid), cache_name=f"profile_{netid}.html"))
            except Exception as e:  # noqa: BLE001
                print(f"skip {netid}: {e}", file=sys.stderr)
                continue
            recent = [p for p in rec["publications"] if (p["year"] or 0) >= 2023]
            rows.append({
                "id": netid, "name": rec["name"], "title": rec["title"], "areas": rec["research_areas"],
                "n_interests": len(rec["research_interests"]), "n_recent_pubs": len(recent),
            })
        (DATA / "directory_summary.json").write_text(json.dumps(rows, indent=1))
        print(f"wrote {len(rows)} rows to data/directory_summary.json")
        return 0

    selection = json.loads(Path(args.selection).read_text())
    starter = set(selection.get("starter", []))
    # Manual corrections from a human check of the scraped records (see data/overrides.json).
    overrides_path = DATA / "overrides.json"
    overrides = json.loads(overrides_path.read_text()).get("overrides", {}) if overrides_path.exists() else {}
    out = []
    for area, netids in selection["areas"].items():
        for netid in netids:
            if args.starter_only and netid not in starter:
                continue
            ov = overrides.get(netid, {})
            rec = build_record(netid, area, netid in starter, args.papers, ov, abstracts=args.abstracts)
            for key, value in ov.items():
                if key not in {"reason", "exclude_titles", "openalex_id"}:
                    rec[key] = value
            out.append(rec)
            print(f"{area[:28]:28s} {rec['name'][:26]:26s} int={len(rec['research_interests'])} "
                  f"topics={len(rec['openalex_topics'])} bio={len(rec['biography'])} "
                  f"home={'Y' if rec['homepage_summary'] else '-'} lab={'Y' if rec['lab'] else '-'} "
                  f"papers={len(rec['publications'])} contact={'Y' if rec['contact']['instructions'] else '-'}")
    meta = {
        "description": "UIUC Siebel School faculty profiles for LabCompass. Every text field carries a source URL.",
        "directory": DIRECTORY_URL,
        "retrieved": time.strftime("%Y-%m-%d"),
        "n_faculty": len(out),
        "areas": list(selection["areas"].keys()),
    }
    Path(args.out).write_text(json.dumps({"meta": meta, "faculty": out}, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {len(out)} faculty to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
