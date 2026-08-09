# Smart Resume Analyzer (Offline Web App)

A fully offline, web-based resume screening system built with **only Python's
standard library** on the backend and **vanilla HTML/CSS/JavaScript** on the
frontend. No Flask, no Django, no third-party packages, no APIs, no internet
connection required.

---

## 1. Problem Statement

Organizations receive hundreds of resumes per job opening. Manually comparing
each one against a Job Description (JD) is slow and error-prone, and
qualified candidates can get overlooked. Existing screening tools are often
costly, cloud-dependent, or built on heavy frameworks — out of reach for
small teams, students, and offline environments. Smart Resume Analyzer
solves this with a browser-based tool that runs entirely on your machine.

## 2. Objectives

- Provide a genuinely offline, dependency-free resume vs. JD analysis tool
- Run as a real web application (not a CLI) via Python's built-in `http.server`
- Implement every piece of text processing, matching, and scoring manually
- Support both **bulk recruiter screening** and **individual candidate
  feedback** in one interface
- Keep the codebase modular and readable for a hackathon/academic setting

## 3. Features

**Bulk Resume Analysis (recruiter mode)**
- Upload one JD (file or pasted text) + any number of resumes (no artificial cap)
- Drag-and-drop multi-file upload with add/remove/clear-all controls
- Sequential server-side processing with live "Analyzing X of N…" progress
- Candidate ranking table: score, skill/experience/education/project match,
  missing skills, recommendation
- Recruiter dashboard: totals, top candidate, highest/average score,
  recommendation-bucket counts
- Multi-candidate comparison view with best-in-category highlighting
- Downloadable Ranking Report and Skill Gap Report (.txt)

**Individual Resume Analysis (candidate mode)**
- Upload exactly one resume + one JD
- Overall score, ATS Compatibility Score, skill/keyword/experience/education/
  project match, Resume Completeness, Hiring Confidence, Interview Readiness
- Resume Completeness checklist (11 sections) with a percentage
- Matched / missing / extra skill tags
- Personalized improvement suggestions generated from the *actual* detected
  gaps (never generic boilerplate)
- Priority Learning Roadmap (High / Medium / Optional), ranked by how often
  each missing skill appears in the JD
- Project Relevance explanation naming the actual keywords found
- Interview Readiness score + 5–10 tailored interview prep topics
- Downloadable Resume Analysis Report and Improvement Report (.txt)

**Both modes**
- No default/sample resumes anywhere in the app — you must upload your own
- Clear, non-crashing error messages for every failure case
- "Clear Uploaded Data" button and an explicit local-processing privacy notice

## 4. Innovation

Beyond basic keyword matching, this project implements ten rule-based,
fully offline metrics:

1. Resume Heat Score (🔥/🟢/🟡/🔴)
2. Skill Gap Meter (matched / missing / extra / coverage %)
3. Hiring Confidence Score (High / Medium / Low)
4. Resume Completeness Score (11-section checklist)
5. Offline ATS Compatibility Score
6. Candidate Comparison (multi-select, best-in-category highlighting)
7. Interview Readiness Score + generated topics
8. Personalized Improvement Suggestions (derived from real gaps)
9. Learning Priority Roadmap (High/Medium/Optional, JD-frequency-ranked)
10. Project Relevance Score with keyword-based explanation

All ten are implemented and active in the app.

## 5. System Architecture

```
Browser (web/index.html, style.css, script.js)
        │  fetch() — multipart/form-data & JSON
        ▼
server.py  (BaseHTTPRequestHandler, ThreadingHTTPServer)
        │  manual multipart parser, routing
        ▼
recruiter_analysis.py ──┐        resume_analysis.py
        │                 \             │
        └────────────► analyzer.py ◄────┘
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
  preprocessing.py     matcher.py         scoring.py
        │                  │                  │
        └──────────┬───────┴──────────┬───────┘
                    ▼                  ▼
                utils.py           skills.py

reports.py  → builds downloadable .txt / .html report strings
config.py   → all weights & thresholds in one place
```

## 6. Workflow

**Bulk Analysis:** Upload JD → Upload N resumes → `POST /analyze-bulk`
streams `{"type":"progress", ...}` NDJSON events as each resume is processed
sequentially, followed by one `{"type":"result", ...}` event with the full
ranking → frontend renders the dashboard and ranking table.

**Individual Analysis:** Upload 1 resume + JD → `POST /analyze-individual`
returns one JSON result → frontend renders the detailed report.

**Reports:** The frontend POSTs the already-computed result back to
`POST /report`, which formats it and returns it as a downloadable attachment
— no data is regenerated or re-uploaded, it's purely reformatted server-side.

## 7. Technologies Used

| Layer | Technology |
|---|---|
| Backend | Python 3 standard library only: `http.server`, `re`, `json`, `os`, `html.parser`, `datetime`, `webbrowser` |
| Frontend | Plain HTML5, hand-written CSS, vanilla JavaScript (`fetch`, `FormData`, `ReadableStream`) |
| Storage | In-memory per-request only; nothing is written to disk unless you explicitly download a report |

## 8. Why No External Libraries

The project constraints explicitly prohibit Flask/Django/FastAPI, pandas/
numpy/sklearn/nltk/spacy, and any network-dependent APIs. This keeps the
project:
- Runnable on any machine with plain Python 3, no `pip install` needed
- Fully auditable — every line of matching/scoring logic is visible and
  hand-written, nothing is a black box
- Genuinely offline — no risk of a hidden network call

## 9. Installation

Requires Python 3.8+. No installation step is needed — there is nothing to
`pip install`.

```bash
git clone <your-repo-url>
cd SmartResumeAnalyzer
```

## 10. How to Run

```bash
python server.py
```

This prints:

```
Running at: http://localhost:8000
```

and opens your default browser automatically. If it doesn't open, visit
`http://localhost:8000` manually.

## 11. How to Use Bulk Analysis

1. From the home screen, choose **Bulk Resume Analysis**.
2. Upload a Job Description file (or switch to the "Paste" tab).
3. Drag & drop or browse to select as many resumes as you need.
4. Set the required years of experience (optional, default 2+).
5. Click **Analyze Resumes** and watch the live progress bar.
6. Review the recruiter dashboard and ranking table.
7. Select two or more candidates and click **Compare Selected** for a
   side-by-side breakdown.
8. Download the Ranking Report, Skill Gap Report, or any individual
   candidate's report.

## 12. How to Use Individual Analysis

1. From the home screen, choose **Individual Resume Analysis**.
2. Upload your resume.
3. Upload or paste the Job Description.
4. Click **Analyze Resume**.
5. Review your score circle, all metrics, skill gaps, completeness
   checklist, suggestions, learning roadmap, project relevance, and
   interview readiness topics.
6. Download the Resume Analysis Report and/or Improvement Report.

## 13. Supported File Formats

- **Plain text:** `.txt`, `.md`, `.html` / `.htm` (HTML tags are stripped
  to plain text using Python's built-in `html.parser`)
- **Documents:** `.pdf` and `.docx`, extracted with hand-written,
  standard-library-only parsers (see `utils.py`):
  - `.docx` is unzipped with `zipfile` and its `word/document.xml` is read
    with `xml.etree.ElementTree` — reliable for virtually any Word-produced
    `.docx`.
  - `.pdf` is parsed by locating each stream object, decoding it according
    to its own `/Filter` (FlateDecode and/or ASCII85Decode, via `zlib` and
    `base64`), and extracting text from `Tj`/`TJ` show operators, using
    `BT...ET` text objects and line-positioning operators to approximate
    line breaks. This covers the large majority of PDFs from Word, Google
    Docs, LibreOffice, browser "Print to PDF", and similar generators.
- **Not supported:** `.doc` (legacy OLE binary format) and `.rtf` — the app
  clearly explains that these require a parser outside the project's
  standard-library-only scope, rather than attempting a partial/incorrect
  parse.
- **PDF caveat:** scanned/image-only PDFs (no embedded text layer) cannot
  be read — there's no OCR here, by design, since that would require a
  third-party library or model. The app reports this clearly instead of
  returning empty or garbled results.

## 14. Screenshots

_Add screenshots here after running the app locally:_
- `screenshots/home.png`
- `screenshots/bulk-upload.png`
- `screenshots/bulk-ranking.png`
- `screenshots/compare.png`
- `screenshots/individual-report.png`

## 15. Demo Video Instructions

Suggested recording flow (matches the interface 1:1):

1. Run `python server.py`, show the browser opening automatically
2. Show the empty Home Dashboard (no default data)
3. Click **Bulk Resume Analysis**
4. Upload a Job Description
5. Upload multiple resumes, show the live "Selected resumes: N" counter
6. Click **Analyze Resumes**, show the progress bar
7. Show the ranking table and recruiter dashboard
8. Show skill gap tags on a candidate row
9. Select 2–3 candidates and click **Compare Selected**
10. Download a report
11. Return to Home
12. Click **Individual Resume Analysis**
13. Upload one resume and a JD
14. Click **Analyze Resume**
15. Show the overall score ring and ATS score
16. Show missing skills and the learning roadmap
17. Show improvement suggestions
18. Download the individual report
19. Click **Clear Uploaded Data** and point out the privacy notice

## 16. GitHub Upload Instructions

```bash
git init
git add .
git commit -m "Initial commit: Smart Resume Analyzer (offline web app)"
git branch -M main
git remote add origin <your-repo-url>
git push -u origin main
```

Consider adding a `.gitignore` entry for `__pycache__/` before committing.

## 17. Future Scope

- Optional local PDF/DOCX text extraction using a manually written, minimal
  parser (still without third-party libraries) for teams that need it
- Persistent local history of past analyses (opt-in, local file storage only)
- Configurable skill database editable from the UI
- Exportable HTML reports with charts (already supported as plain HTML;
  charts would need hand-rolled SVG)

## 18. Limitations

- `.pdf` extraction is a hand-written best-effort parser, not a full PDF
  specification implementation — scanned/image PDFs and a minority of
  exotic embedded-font encodings (e.g. certain CID/Type0 fonts) may
  extract poorly or not at all. `.txt`/`.docx` are the most reliable formats.
- `.doc` (legacy binary) and `.rtf` remain unsupported by design, since a
  reliable standard-library-only parser isn't practical for those formats
- Skill/keyword matching is phrase-based, not semantic — synonyms outside
  the curated skill database won't be recognized
- Very large batches are processed sequentially in a single request; for
  extremely large batches, browser upload time will dominate rather than
  server processing time
- The "ATS Compatibility Score" is a self-contained heuristic and does not
  represent any specific commercial ATS product

## 19. Folder Structure

```
SmartResumeAnalyzer/
│
├── server.py              # stdlib HTTP server, routing, multipart parsing
├── main.py                 # thin entry point (python main.py == python server.py)
├── config.py                # all weights & thresholds in one file
├── analyzer.py               # shared single-resume-vs-JD analysis core
├── preprocessing.py           # text cleaning, tokenizing, stop-words
├── matcher.py                  # skill/keyword/education/experience/project matching
├── scoring.py                   # scoring formulas (ATS, heat, confidence, etc.)
├── skills.py                     # manually curated skill database
├── resume_analysis.py             # individual candidate workflow
├── recruiter_analysis.py           # bulk recruiter workflow, ranking, comparison
├── reports.py                       # .txt / .html report generation
├── utils.py                          # filenames, text extraction, contact regex
│
├── web/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── uploads/                # present per required structure; unused by default —
│   └── .gitkeep             # nothing is persisted unless you download a report
│
└── README.md
```

---
Built entirely offline with Python's standard library and vanilla web
technologies — no APIs, no frameworks, no external packages.
