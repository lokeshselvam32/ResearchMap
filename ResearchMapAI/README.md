# ResearchMate AI – Academic Research Analyst

An integrated, evidence-based Academic Research Analyst platform built with Flask, modular Python research pipelines, multi-source scholarly APIs (**OpenAlex**, **Crossref**, **Semantic Scholar**), PDF text/section extraction, multi-model AI synthesis (**Gemini**, **Groq**, **OpenRouter**), interactive statistical visualizations, and academic report exports (**PDF**, **DOCX**, **CSV** with **APA 7** citations).

## Systematic Workflow

`Research → Collect → Clean → Analyze → Compare → Interpret → Identify Gaps → Generate Reports`

1. **Research Problem & Objectives (`researchmate/problem_objectives.py`)** — Identifies domain, keywords, research problem statement, scope, boundaries, primary/secondary objectives, and target research questions (`RQ1–RQ4`).
2. **Multi-Source Data Collection & Cleaning (`researchmate/collection_cleaning.py`)** — Aggregates papers from OpenAlex, Crossref, Semantic Scholar, and user-uploaded PDFs; deduplicates by DOI and normalized title; validates DOIs; normalizes dates and authors; flags missing metadata.
3. **Structured Analysis, Patterns & Candidate Gaps (`researchmate/analysis_patterns.py`)** — Extracts per-paper objectives, problem statements, methodologies, algorithms, datasets, metrics, results, and limitations (explicitly marking missing items as `"Not reported"`). Generates literature review tables, comparative matrices, pattern summaries, and candidate research gaps backed by source references.
4. **Statistical Analysis & Visualizations (`researchmate/analytics.py`)** — Calculates descriptive statistics (citation mean/median/totals, year span, metadata completeness) and chart-ready distributions for publication trends (line), methodology comparison (bar), domain distribution (pie), and algorithm frequency (bar).
5. **Report Preparation & Exports (`researchmate/reports.py`)** — Generates structured 10-section academic reports with APA 7th edition references in **PDF** (ReportLab), **DOCX** (`python-docx`), and **CSV**.
6. **Essential Research Skills & Quality Rules (`researchmate/skills.py`)** — Enforces strict academic integrity: never invents papers/DOIs, marks missing items as `"Not reported"`, separates source evidence from AI interpretation, and labels gaps as *candidate* research gaps.
7. **Optional Login & User History (`app.py`)** — Guest access works without sign-in; optional SQLite-backed accounts (`users` / `history` tables) preserve chat and research sessions across visits.

## API Endpoints

- `GET /` — Modern Gemini/ChatGPT-inspired Academic Research Analyst Dashboard.
- `GET /api/skills` — Returns the 12 Essential Research Skills and Academic Quality Rules.
- `POST /api/problem` — Module 1 & 2 framing (research problem, objectives, keywords, RQs).
- `GET /api/search?q=...` — OpenAlex scholarly search with Crossref fallback.
- `GET /api/collect?q=...&sources=openalex,crossref,semanticscholar` — Multi-source collection + deduplication/cleaning + analytics.
- `POST /api/upload-pdf` — Extracts text, academic sections, DOI, and metadata from uploaded `.pdf` files.
- `POST /api/analytics` — Computes descriptive statistics and chart datasets.
- `POST /api/analyze` — Runs structured academic synthesis and multi-model cross-checks across Gemini, Groq, and OpenRouter.
- `POST /api/report` — Exports aligned multi-section PDF report.
- `POST /api/report/docx` — Exports structured DOCX report.
- `POST /api/report/csv` — Exports cleaned literature review dataset as CSV.
- `POST /api/chat` — Conversational AI assistant with automatic provider fallback.
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET/POST /api/history` — Optional account & saved history endpoints.

## Run Locally (Windows PowerShell)

```powershell
cd "$HOME\Downloads\ResearchMapAI"
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Configure provider keys in `.env` (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENALEX_API_KEY`).

## Run Tests

```powershell
python -m pytest -v
```
