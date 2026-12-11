# ResearchMap AI

A Flask MVP for discovering scholarly research across disciplines through OpenAlex, analyzing selected papers with Gemini, Groq, and OpenRouter, and exporting a literature review as a PDF.

## Features

- Search up to 100 scholarly works from OpenAlex for a research topic, with Crossref as a fallback if OpenAlex is unavailable. Results are paginated 20 at a time.
- Chat normally with ResearchMap AI about greetings, capabilities, and general questions. Use **Map research** when you want scholarly search results instead.
- Browse publication years, authors, journals, abstracts, and citation counts.
- Select up to 50 papers. Gemini is tried first for the detailed review, with Groq and OpenRouter as automatic fallbacks. Other configured models cross-check the review and provide a cautious five-year outlook.
- Download a structured, study-ready PDF targeting about 30 pages when the supplied evidence supports that length. Each report gets a unique report ID on its cover and in its filename.
- Keep provider credentials on the server; API keys are not sent to the browser or stored in this repository.

AI-generated syntheses and gap suggestions are exploratory. Verify interpretations, citations, and research claims against the original publications.

## Analysis pipeline

```mermaid
flowchart TD
    A[ResearchMap AI] --> B[Flask backend]
    B --> C[AI model manager]
    C --> G[Gemini]
    C --> Q[Groq]
    C --> O[OpenRouter]
    G --> R[Research analysis]
    Q --> R
    O --> R
    R --> S[Summary]
    R --> P[Comparative perspective]
    R --> L[Literature mapping]
    S --> D[Research report]
    P --> D
    L --> D
```

## Run locally (Windows PowerShell)

Use Python 3.10 or newer:

```powershell
cd "$HOME\Downloads\ResearchMapAI"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:OPENALEX_API_KEY = "your OpenAlex key"
$env:GEMINI_API_KEY = "your Gemini API key"
$env:GROQ_API_KEY = "your Groq key"
$env:OPENROUTER_API_KEY = "your OpenRouter key"
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). OpenAlex searches may work without a key at lower rate limits. Configure at least one of `GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY`; available models are tried in that order. Defaults are `gemini-3.5-flash-lite`, `openai/gpt-oss-120b`, and `openai/gpt-4o`; set `GEMINI_MODEL`, `GROQ_MODEL`, or `OPENROUTER_MODEL` to choose another supported model. For deployment, configure these values as environment variables in the hosting service rather than committing them.

## API endpoints

- `GET /api/search?q=...` — search OpenAlex (up to 100 results).
- `POST /api/chat` — answer a conversational message using the first available configured provider, with automatic fallback.
- `POST /api/analyze` — send up to 50 selected works through the configured providers, with automatic review fallback and cross-checks.
- `POST /api/report` — generate a study-ready PDF targeting about 30 pages when the evidence supports it.
