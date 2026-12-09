# LabCompass

LabCompass helps a prospective graduate student find UIUC faculty whose research fits their interests. Paste a research interest, a paper title, or an abstract, and it returns five faculty matches. Each match shows **why** it matched: the research interest or publication that supports it, with a link to the source, plus the lab link and any published instructions for prospective students.

It compares two ranking methods:

- **BM25**: keyword ranking over each person's research interests, lab and research descriptions, and recent paper titles.
- **Hybrid**: BM25 fused with semantic (embedding) search using reciprocal rank fusion.

Course project for CS 410 Text Information Systems (Fall 2026), UIUC. Team: Sean Nian, Daniel Lee, Tony Hong.

## Install

Requires Python 3.10 or newer.

```bash
git clone https://github.com/seannian/LabCompass.git
cd LabCompass
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The first semantic or hybrid search downloads the `sentence-transformers/all-MiniLM-L6-v2` model (about 90 MB) from Hugging Face. After that it works offline.

## Run the web app

```bash
python app.py
```

Open http://127.0.0.1:8000. The site has two pages:

- **Find a match** (`/`): type or paste your research interest and press **Find faculty**. Use the area chips under **Only show** to limit results to some research areas, or tick **Compare BM25 vs. hybrid** to see both rankings side by side.
- **Browse faculty** (`/browse`): every faculty member grouped by research area. Type a name (or a word from someone's interests or lab) to look them up, and click area chips to filter. **Find similar** on a card runs a match search using that person's interests. Filters are kept in the URL, so a filtered view can be shared as a link, e.g. `/browse?area=Security+and+Privacy`.

On **Find a match**, expand **Search options** to enter up to three interests. Results favor faculty with evidence for more of your interests. Mark an interest **Required** to exclude faculty without a matching passage for it. **Rank publications first** searches papers, groups them by faculty, and shows up to three relevant publications per person. Each card shows the evidence for each interest.

Use **Save to shortlist** to compare faculty from different searches. The shortlist stays in the current browser and keeps each saved result's evidence, lab links, and published contact instructions.

To search from a résumé, upload a PDF, PNG, or JPEG under **Find a match**, select **Extract text**, and review the text before selecting **Find faculty**. Files can be up to 8 MB. Local extraction supports PDFs of up to five pages. LabCompass processes local uploads on the server running the app, removes temporary files after extraction, and saves only the faculty evidence and a résumé label when you shortlist a match.

To use Gemini vision, choose **Gemini research interests** and enter a key from [Google AI Studio](https://aistudio.google.com/apikey). LabCompass forwards the document and key to Google's Gemini API when you select **Extract text**. Gemini uses the document's visual layout and content to suggest short, evidence-based research interests. Review the suggestions before searching. The key stays in the page until you clear the résumé, switch to local extraction, or reload.

Résumé uploads use Poppler for PDFs and Tesseract for scans and photos. Install the tools on the machine running LabCompass and make them available on its `PATH`.

```bash
brew install poppler tesseract                  # macOS with Homebrew
sudo apt install poppler-utils tesseract-ocr   # Debian or Ubuntu
```

To run without downloading the embedding model (BM25 only):

```bash
python app.py --bm25-only
```

## Sample search

From the command line:

```bash
python -m labcompass "I want to repair machine-checked proofs when software changes" --method bm25 -k 3
```

```
1. Talia Ringer (Programming Languages / Formal Methods / Software Engineering)  score=11.44
     Publication: Proof Repair and (Co)algebra Equivalences
     source: https://arxiv.org/pdf/2610.36669
     profile: https://siebelschool.illinois.edu/about/people/department-faculty/tringer
2. Lingming Zhang (Programming Languages / Formal Methods / Software Engineering)  score=10.1832
     Publication: A Survey of LLM-based Software Repair: Taxonomies, Design Paradigms, and Applications
     source: https://doi.org/10.1145/3845995
     profile: https://siebelschool.illinois.edu/about/people/department-faculty/lingming
3. Madhusudan Parthasarathy (Programming Languages / Formal Methods / Software Engineering)  score=7.3754
     Research interest (Illinois profile): Reasoning with heaps in software verification (Natural proofs,
     Strand, separation logic);
     source: https://siebelschool.illinois.edu/about/people/department-faculty/madhu
     profile: https://siebelschool.illinois.edu/about/people/department-faculty/madhu
```

From Python:

```python
from labcompass import search

search("I want to repair machine-checked proofs when software changes")              # BM25
# ['tringer', 'lingming', 'madhu', 'tyxu', 'meseguer']
search("I want to repair machine-checked proofs when software changes", method="hybrid")
```

`search()` returns ranked faculty ids; pass `areas=["Security and Privacy", ...]` to keep only people in those areas. `LabCompass().search_with_evidence(...)` returns the same ranking with names, evidence passages, source links, and contact details.

Run the tests with `pytest`.

## Data

`data/faculty.json` holds all 124 research-track faculty in the Illinois Siebel School of Computing and Data Science (the 30 teaching and clinical faculty are left out, since their profiles rarely describe research an applicant could join). Each person is filed under one research area:

| Area | Faculty |
|---|---|
| Artificial Intelligence | 32 |
| Systems and Networking | 15 |
| Programming Languages / Formal Methods / Software Engineering | 12 |
| Compilers, Architecture, and Parallel Computing | 12 |
| Interactive Computing | 11 |
| Security and Privacy | 10 |
| Data and Information Systems | 9 |
| Theory and Algorithms | 9 |
| Bioinformatics and Computational Biology | 5 |
| Computers and Education | 5 |
| Scientific Computing | 4 |

Each record has the person's name, title, Illinois profile URL, research interests, biography, up to three recent papers (2022 or later) with years and links, lab name and description when one is linked, the profile email, and any instructions for prospective students found on their own website. **Every text field stores the URL it came from**, so each claim shown to an applicant can be traced to a source.

Sources, in order of preference:

1. **Illinois faculty profiles** ([department directory](https://siebelschool.illinois.edu/about/people/all-faculty/department-faculty)): name, title, email, research interests, biography, links, and the publications some profiles list.
2. **[OpenAlex](https://openalex.org)**: recent papers when the profile lists fewer than three since 2022. People are matched by name against a one-time download of every OpenAlex author whose last known institution is UIUC; when several share a name, the one who publishes in computing wins. Only works where OpenAlex records this person with a UIUC affiliation are kept, because OpenAlex sometimes merges different people who share a common name. OpenAlex research topics are used only when a profile has neither research interests nor a biography. No API key is needed: the build stays inside OpenAlex's free daily allowance, and everything it fetches is cached.
3. **Faculty and lab websites** linked from the profile: a short research summary, lab description, and prospective-student instructions.

The current file has 357 papers (283 from OpenAlex, 64 from Illinois profiles, 10 from faculty websites or arXiv), 21 labs, and prospective-student instructions for 38 people.

### Checking the records

Every record was checked against its sources after scraping. The checks found and fixed people merged with someone else of the same name in OpenAlex, author lists parsed as paper titles, software releases listed as papers, website paragraphs that were news or alumni lists instead of research descriptions, and contact notes that were navigation links. Each correction is in `data/overrides.json` with its reason (84 people have at least one). Problems that could not be fixed from public sources are listed under `unresolved` in the same file; most are faculty whose profile and website say almost nothing about their research, so they rarely match a query.

### Rebuilding the dataset

```bash
python scripts/build_dataset.py              # uses data/selection.json, writes data/faculty.json
python scripts/build_dataset.py --list-all   # summarize all department profiles to choose faculty
```

The bundled dataset uses paper titles. To try publication ranking with more papers per faculty member and available OpenAlex abstracts, build into a separate file:

```bash
python scripts/build_dataset.py --papers 12 --abstracts --out /tmp/labcompass-expanded.json
python app.py --data /tmp/labcompass-expanded.json
```

```bash
python scripts/make_selection.py             # regenerate data/selection.json from the directory summary
python scripts/check_dataset.py              # flag records that most likely need a look
python scripts/merge_reviews.py review.json  # validate proposed corrections and merge them into overrides
```

- `data/selection.json` lists who is included, by area.
- `data/overrides.json` holds corrections from the record review: a field to replace, papers to exclude (`exclude_titles`, after which the build backfills the next paper), or the right OpenAlex author to use (`openalex_id`). Each override records its reason.
- Fetched pages are cached in `data/cache/` (not committed).

## Ranking methods

**Documents and passages.** Each faculty member's record is split into passages: each research interest, each paper title, and short (≤60-word) chunks of the lab description, biography, and website summary (`labcompass/corpus.py`).

**BM25** (`labcompass/bm25.py`). Okapi BM25 with k1 = 1.2 and b = 0.75 over the concatenation of a person's passages. Text is lowercased, stopwords are removed (including words like "research" and "interested" that appear in nearly every profile or query), and words are lightly stemmed so "proofs" matches "proof" (`labcompass/text.py`).

**Semantic** (`labcompass/semantic.py`). Each passage is embedded once with `all-MiniLM-L6-v2` ([Sentence Transformers semantic search](https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html)); the embeddings are cached in `data/`. A person's score is the cosine similarity between the applicant's text and their best-matching passage. We score passages rather than one embedding per profile because the model only reads the first 256 tokens of its input, and because the best passage doubles as the evidence we show.

**Hybrid** (`labcompass/fusion.py`). Reciprocal rank fusion ([Cormack, Clarke & Büttcher, SIGIR 2009](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf)) of the BM25 and semantic rankings: score(d) = Σ 1/(60 + rank(d)). Ties are broken by BM25 order.

**Evidence.** For each result, the app shows the passage that best explains the match (by matched BM25 term weights, plus semantic similarity for the hybrid method) and the most relevant publication, each with its source link. Matched words are highlighted.

## Evaluation

We compare BM25 and hybrid with precision@5 on 12 held-out queries in `eval/queries.json`: four keyword searches, four plain-language research interests, and four applicant profiles with a paper title and short abstract. The three `dev` queries, including the demo query, were used during development and are not scored.

Precision@5 is the fraction of the first five results judged relevant. The mean gives each query equal weight.

1. **Save both rankings**: `python eval/run_systems.py` writes `eval/runs/bm25.json` and `eval/runs/hybrid.json` (and `semantic.json` for reference).
2. **Pool and blind**: `python eval/make_pool.py` merges each query's top five from both systems, removes duplicates, shuffles them, and writes `eval/judgments.csv` without saying which system returned whom.
3. **Judge**: for each row, set `relevant` to 1 when a stated interest or publication directly supports the applicant's topic, otherwise 0, and paste the supporting link in `support_link`. Write `ambiguous` in `notes` for unclear cases; a second teammate records their call in `second_reviewer`, which overrides `relevant`.
4. **Score**: `python eval/score.py` prints per-query precision@5 and the mean for each system (`--markdown` for a table).

### Results

These preliminary results use 83 AI-generated relevance judgments based on faculty research statements and publications. Ranking sources were hidden during judging. Tony Hong verified the judgments. Each judgment includes a source and a short rationale. [Judgment sheet](eval/judgments.csv)

| Query | bm25 P@5 | hybrid P@5 |
|---|---|---|
| k1 | 1.00 | 1.00 |
| k2 | 1.00 | 1.00 |
| k3 | 0.60 | 0.60 |
| k4 | 1.00 | 1.00 |
| p1 | 0.80 | 0.80 |
| p2 | 0.80 | 0.80 |
| p3 | 0.20 | 0.40 |
| p4 | 0.80 | 0.80 |
| a1 | 0.20 | 0.40 |
| a2 | 0.00 | 0.40 |
| a3 | 0.80 | 1.00 |
| a4 | 1.00 | 1.00 |
| **Mean** | **0.683** | **0.767** |

Hybrid had higher precision@5 on four queries and tied BM25 on eight. For `a2`, the low-latency model-serving query, hybrid returned two relevant faculty in its top five and BM25 returned zero. Hybrid retrieved Josep Torrellas for work on reducing inference latency in power-limited clusters and Volodymyr Kindratenko for his stated research interest in model serving. [PowerGrad paper](https://experts.illinois.edu/en/publications/powergrad-hierarchical-power-management-for-power-limited-ml-infe/) · [Kindratenko's Illinois profile](https://siebelschool.illinois.edu/about/people/department-faculty/kindrtnk)

## Repository layout

```
app.py                     Flask web app: match and browse pages, /api/search, /api/faculty
labcompass/                search library: text processing, BM25, semantic index, RRF, evidence
static/                    the two pages (index.html, browse.html) and their JS/CSS
scripts/build_dataset.py   builds data/faculty.json from public sources
data/                      faculty.json, selection.json, overrides.json
eval/                      queries, saved rankings, pooling and scoring scripts
tests/                     pytest suite
```

## Limitations

- Coverage is the 124 research-track faculty in the Siebel School; affiliate faculty in other departments are not included. About 20 records have very little descriptive text because their public profiles have little.
- Profiles and websites change; `meta.retrieved` in `data/faculty.json` records when the data was collected. Check the linked sources before contacting anyone.
- Prospective-student instructions are found with a simple text pattern. If none is shown, the person may still have instructions somewhere we did not look.
