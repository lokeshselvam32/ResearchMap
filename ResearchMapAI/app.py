from contextlib import contextmanager
import json
import os
import re
import sqlite3
import time
import uuid
from io import BytesIO
from xml.sax.saxutils import escape

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file, session
from werkzeug.security import check_password_hash, generate_password_hash

from researchmate.analysis_patterns import build_analyst_prompt, enrich_analysis_result
from researchmate.analytics import compute_research_analytics
from researchmate.collection_cleaning import (
    clean_and_deduplicate_papers,
    extract_pdf_document,
    search_semantic_scholar,
)
from researchmate.problem_objectives import build_problem_and_objectives
from researchmate.reports import (
    build_csv_export,
    build_docx_report,
    build_pdf_report,
    build_section_pdf,
    pdf_text,
)
from researchmate.skills import ACADEMIC_QUALITY_RULES, ESSENTIAL_RESEARCH_SKILLS

load_dotenv(override=False)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "researchmap-dev-secret-key")
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "researchmap.db")

OPENALEX_URL = "https://api.openalex.org/works"
CROSSREF_URL = "https://api.crossref.org/works"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MAX_RESULTS = 100
MAX_SELECTED = 50
REPORT_TARGET_PAGES = 30
REPORT_MAX_OUTPUT_TOKENS = 32768
OPENROUTER_REPORT_MAX_OUTPUT_TOKENS = 16000
FORECAST_HORIZON_YEARS = 5
MAX_CHAT_MESSAGES = 12
MAX_CHAT_USER_MESSAGE_CHARS = 4000
MAX_CHAT_HISTORY_MESSAGE_CHARS = 12000
CHAT_MAX_OUTPUT_TOKENS = 1024
CHAT_SYSTEM_PROMPT = """You are ResearchMap AI, a friendly general-purpose chatbot inside a research
discovery website. Respond naturally to greetings, small talk, and everyday questions. Explain that
the site can chat, search scholarly literature, and create literature maps from selected papers.
Do not claim to have searched papers or live sources unless the user has used the research search.
Keep replies clear and concise, and acknowledge uncertainty when appropriate."""
PROVIDER_ENV_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}
PROVIDER_LABELS = {
    "gemini": "Gemini",
    "groq": "Groq",
    "openrouter": "OpenRouter",
}
PROVIDER_ORDER = ("gemini", "groq", "openrouter")


def decode_abstract(inverted_index):
    if not isinstance(inverted_index, dict):
        return ""
    words = {}
    for word, positions in inverted_index.items():
        if isinstance(positions, list):
            for position in positions:
                if isinstance(position, int) and position >= 0:
                    words[position] = word
    return " ".join(words[index] for index in sorted(words))


def normalize_work(work):
    authorships = work.get("authorships") or []
    authors = [
        author.get("author", {}).get("display_name", "")
        for author in authorships
        if author.get("author", {}).get("display_name")
    ]
    primary_location = work.get("primary_location") or {}
    source = primary_location.get("source") or {}
    return {
        "id": work.get("id", ""),
        "title": work.get("title") or "Untitled work",
        "year": work.get("publication_year"),
        "authors": authors[:8],
        "abstract": decode_abstract(work.get("abstract_inverted_index")),
        "doi": work.get("doi"),
        "url": work.get("id"),
        "journal": source.get("display_name"),
        "type": work.get("type"),
        "cited_by_count": work.get("cited_by_count", 0),
        "source_api": "OpenAlex",
    }


def normalize_crossref_work(work):
    authors = []
    for author in work.get("author") or []:
        if not isinstance(author, dict):
            continue
        name = " ".join(part for part in (author.get("given"), author.get("family")) if part)
        if name:
            authors.append(name)

    issued = work.get("issued")
    date_parts = issued.get("date-parts") or [] if isinstance(issued, dict) else []
    first_date = date_parts[0] if date_parts and isinstance(date_parts[0], list) else []
    year = first_date[0] if first_date else None
    titles = work.get("title") if isinstance(work.get("title"), list) else []
    journals = work.get("container-title") if isinstance(work.get("container-title"), list) else []
    return {
        "id": work.get("URL", ""),
        "title": titles[0] if titles else "Untitled work",
        "year": year,
        "authors": authors[:8],
        "abstract": "",
        "doi": work.get("DOI"),
        "url": work.get("URL"),
        "journal": journals[0] if journals else None,
        "type": work.get("type"),
        "cited_by_count": work.get("is-referenced-by-count", 0),
        "source_api": "Crossref",
    }


def search_crossref(query):
    params = {
        "query.bibliographic": query,
        "rows": MAX_RESULTS,
        "select": "DOI,title,author,issued,container-title,type,is-referenced-by-count,URL",
    }
    try:
        response = requests.get(CROSSREF_URL, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        app.logger.exception("Crossref search request failed")
        raise RuntimeError(
            "OpenAlex and Crossref search services are temporarily unavailable. Please try again shortly."
        ) from exc
    except ValueError as exc:
        app.logger.exception("Crossref returned invalid JSON")
        raise RuntimeError(
            "OpenAlex and Crossref search services returned unreadable responses. Please try again shortly."
        ) from exc

    items = (payload.get("message") or {}).get("items")
    if not isinstance(items, list):
        raise RuntimeError("Crossref returned an unexpected response.")
    return [
        normalize_crossref_work(work)
        for work in items
        if isinstance(work, dict)
        and any(isinstance(title, str) and title.strip() for title in (work.get("title") or []))
    ]


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/search")
def search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify(error="Enter a research topic to search."), 400
    if len(query) > 250:
        return jsonify(error="Search topics must be 250 characters or fewer."), 400

    params = {
        "search": query,
        "per-page": MAX_RESULTS,
        "select": "id,title,publication_year,authorships,abstract_inverted_index,doi,primary_location,type,cited_by_count",
        "sort": "relevance_score:desc",
    }
    api_key = os.getenv("OPENALEX_API_KEY", "").strip()
    if api_key:
        params["api_key"] = api_key

    try:
        response = requests.get(OPENALEX_URL, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException:
        app.logger.exception("OpenAlex search request failed")
        try:
            papers = search_crossref(query)
        except RuntimeError as exc:
            return jsonify(error=str(exc)), 502
        return jsonify(query=query, papers=papers, source="Crossref")
    except ValueError:
        app.logger.exception("OpenAlex returned invalid JSON")
        try:
            papers = search_crossref(query)
        except RuntimeError as exc:
            return jsonify(error=str(exc)), 502
        return jsonify(query=query, papers=papers, source="Crossref")

    results = payload.get("results")
    if not isinstance(results, list):
        return jsonify(error="OpenAlex returned an unexpected response."), 502
    return jsonify(query=query, papers=[normalize_work(work) for work in results], source="OpenAlex")


def request_gemini(prompt):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("AI analysis is not configured. Set GEMINI_API_KEY on the server.")

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    try:
        for attempt in range(3):
            response = requests.post(
                GEMINI_URL.format(model=model),
                params={"key": api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "maxOutputTokens": REPORT_MAX_OUTPUT_TOKENS,
                    },
                },
                timeout=180,
            )
            try:
                response.raise_for_status()
                break
            except requests.HTTPError as exc:
                if exc.response is None or exc.response.status_code != 503 or attempt == 2:
                    raise
                app.logger.warning("Gemini returned 503; retrying analysis (%s/2)", attempt + 1)
                time.sleep(attempt + 1)
        payload = response.json()
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        app.logger.error("Gemini analysis request failed (%s)", status)
        if status == 503:
            raise RuntimeError("Gemini is temporarily unavailable after automatic retries. Please try again shortly.") from exc
        raise RuntimeError("Gemini could not complete the analysis. Please try again.") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.exception("Gemini returned an unreadable response")
        raise RuntimeError("Gemini returned an unreadable analysis. Please try again.") from exc

    if not isinstance(result, dict):
        raise RuntimeError("Gemini returned an unexpected analysis format.")
    return result


def request_groq(prompt, max_tokens=2048):
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Groq comparison is not configured. Set GROQ_API_KEY on the server.")

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    try:
        response = requests.post(
            GROQ_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "Return a careful, evidence-grounded review in valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": max_tokens,
            },
            timeout=180,
        )
        response.raise_for_status()
        payload = response.json()
        text = payload["choices"][0]["message"]["content"]
        result = json.loads(text)
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        app.logger.error("Groq comparison request failed (%s)", status)
        if status in (401, 403):
            raise RuntimeError("Groq rejected the API key or account permissions. Check GROQ_API_KEY.") from exc
        if status in (402, 429):
            raise RuntimeError(
                "Groq reported a usage, billing, or rate limit. Check your Groq account limits."
            ) from exc
        raise RuntimeError("Groq could not complete the comparison. Please try again.") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.exception("Groq returned an unreadable response")
        raise RuntimeError("Groq returned an unreadable comparison. Please try again.") from exc

    if not isinstance(result, dict):
        raise RuntimeError("Groq returned an unexpected comparison format.")
    return result


def request_openrouter(prompt, max_tokens=2048):
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OpenRouter comparison is not configured. Set OPENROUTER_API_KEY on the server.")

    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o").strip()
    try:
        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "Return a careful, evidence-grounded review in valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": max_tokens,
            },
            timeout=180,
        )
        response.raise_for_status()
        payload = response.json()
        text = payload["choices"][0]["message"]["content"]
        result = json.loads(text)
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        app.logger.error("OpenRouter comparison request failed (%s)", status)
        if status in (401, 403):
            raise RuntimeError(
                "OpenRouter rejected the API key or account permissions. Check OPENROUTER_API_KEY."
            ) from exc
        if status in (402, 429):
            raise RuntimeError(
                "OpenRouter reported a usage, billing, or rate limit. Check your account limits."
            ) from exc
        raise RuntimeError("OpenRouter could not complete the comparison. Please try again.") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.exception("OpenRouter returned an unreadable response")
        raise RuntimeError("OpenRouter returned an unreadable comparison. Please try again.") from exc

    if not isinstance(result, dict):
        raise RuntimeError("OpenRouter returned an unexpected comparison format.")
    return result


def request_literature_review(provider, prompt):
    if provider == "gemini":
        return request_gemini(prompt)
    if provider == "groq":
        return request_groq(prompt, max_tokens=REPORT_MAX_OUTPUT_TOKENS)
    if provider == "openrouter":
        return request_openrouter(prompt, max_tokens=OPENROUTER_REPORT_MAX_OUTPUT_TOKENS)
    raise ValueError(f"Unknown AI provider: {provider}")


def request_chat_from_provider(provider, messages):
    api_key = os.getenv(PROVIDER_ENV_KEYS[provider], "").strip()
    if not api_key:
        raise RuntimeError(f"{PROVIDER_LABELS[provider]} is not configured.")

    if provider == "gemini":
        url = GEMINI_URL.format(model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip())
        request_kwargs = {
            "params": {"key": api_key},
            "json": {
                "systemInstruction": {"parts": [{"text": CHAT_SYSTEM_PROMPT}]},
                "contents": [
                    {
                        "role": "model" if message["role"] == "assistant" else "user",
                        "parts": [{"text": message["content"]}],
                    }
                    for message in messages
                ],
                "generationConfig": {"maxOutputTokens": CHAT_MAX_OUTPUT_TOKENS},
            },
        }
    elif provider in ("groq", "openrouter"):
        url = GROQ_URL if provider == "groq" else OPENROUTER_URL
        model_env = "GROQ_MODEL" if provider == "groq" else "OPENROUTER_MODEL"
        default_model = "openai/gpt-oss-120b" if provider == "groq" else "openai/gpt-4o"
        request_kwargs = {
            "headers": {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            "json": {
                "model": os.getenv(model_env, default_model).strip(),
                "messages": [
                    {"role": "system", "content": CHAT_SYSTEM_PROMPT},
                    *messages,
                ],
                "max_tokens": CHAT_MAX_OUTPUT_TOKENS,
            },
        }
    else:
        raise ValueError(f"Unknown AI provider: {provider}")

    try:
        response = requests.post(url, timeout=90, **request_kwargs)
        response.raise_for_status()
        payload = response.json()
        if provider == "gemini":
            parts = payload["candidates"][0]["content"]["parts"]
            reply = "\n".join(
                part["text"] for part in parts
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            )
        else:
            reply = payload["choices"][0]["message"]["content"]
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "network error"
        app.logger.error("%s chat request failed (%s)", PROVIDER_LABELS[provider], status)
        if status in (401, 403):
            raise RuntimeError(f"{PROVIDER_LABELS[provider]} rejected its API key or account permissions.") from exc
        if status == 429:
            raise RuntimeError(f"{PROVIDER_LABELS[provider]} is rate limited.") from exc
        if status == 503:
            raise RuntimeError(f"{PROVIDER_LABELS[provider]} is temporarily unavailable.") from exc
        raise RuntimeError(f"{PROVIDER_LABELS[provider]} could not answer.") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        app.logger.exception("%s returned an unreadable chat response", PROVIDER_LABELS[provider])
        raise RuntimeError(f"{PROVIDER_LABELS[provider]} returned an unreadable response.") from exc

    if not isinstance(reply, str) or not reply.strip():
        raise RuntimeError(f"{PROVIDER_LABELS[provider]} returned an empty chat response.")
    return reply.strip()


@app.post("/api/chat")
def chat():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Send chat messages as a JSON object."), 400
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages or len(messages) > MAX_CHAT_MESSAGES:
        return jsonify(error=f"Send between 1 and {MAX_CHAT_MESSAGES} recent chat messages."), 400

    safe_messages = []
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
            return jsonify(error="The chat history is invalid."), 400
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            return jsonify(error="Chat messages must contain text."), 400
        message_limit = (
            MAX_CHAT_USER_MESSAGE_CHARS
            if message["role"] == "user"
            else MAX_CHAT_HISTORY_MESSAGE_CHARS
        )
        if len(content) > message_limit:
            return jsonify(error=f"Chat messages must be {message_limit} characters or fewer."), 400
        safe_messages.append({"role": message["role"], "content": content.strip()})
    if safe_messages[-1]["role"] != "user":
        return jsonify(error="The latest chat message must be from the user."), 400
    if safe_messages[0]["role"] != "user":
        return jsonify(error="Chat history must start with a user message."), 400

    available_providers = [
        provider for provider in PROVIDER_ORDER
        if os.getenv(PROVIDER_ENV_KEYS[provider], "").strip()
    ]
    if not available_providers:
        return jsonify(error="Chat is not configured. Set at least one AI provider API key."), 503

    failures = []
    for provider in available_providers:
        try:
            reply = request_chat_from_provider(provider, safe_messages)
            return jsonify(
                reply=reply,
                provider=PROVIDER_LABELS[provider],
                fallbacks=failures,
                not_configured=[
                    PROVIDER_LABELS[name] for name in PROVIDER_ORDER
                    if name not in available_providers
                ],
            )
        except RuntimeError as exc:
            failures.append({"provider": PROVIDER_LABELS[provider], "error": str(exc)})

    details = "; ".join(f"{item['provider']}: {item['error']}" for item in failures)
    return jsonify(error=f"No configured chatbot model could answer. {details}"), 503


@app.get("/api/skills")
def skills_endpoint():
    return jsonify(
        skills=ESSENTIAL_RESEARCH_SKILLS,
        quality_rules=ACADEMIC_QUALITY_RULES,
    )


@app.post("/api/problem")
def problem_endpoint():
    body = request.get_json(silent=True) or {}
    topic = str(body.get("topic") or body.get("query") or "").strip()
    if not topic:
        return jsonify(error="Enter a research topic to identify the problem and objectives."), 400
    if len(topic) > 250:
        return jsonify(error="Research topics must be 250 characters or fewer."), 400

    available_providers = [
        provider for provider in PROVIDER_ORDER
        if os.getenv(PROVIDER_ENV_KEYS[provider], "").strip()
    ]

    def _call_provider(prompt):
        for provider in available_providers:
            try:
                return request_literature_review(provider, prompt)
            except RuntimeError:
                continue
        raise RuntimeError("No provider available")

    framing = build_problem_and_objectives(
        topic,
        call_provider_fn=_call_provider if available_providers else None,
    )
    return jsonify(problem=framing)


@app.get("/api/collect")
def collect_endpoint():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify(error="Enter a research topic to collect publications."), 400
    if len(query) > 250:
        return jsonify(error="Search topics must be 250 characters or fewer."), 400

    raw_sources = request.args.get("sources", "openalex,crossref,semanticscholar")
    requested_sources = {s.strip().lower() for s in raw_sources.split(",") if s.strip()}
    if not requested_sources:
        requested_sources = {"openalex", "crossref", "semanticscholar"}

    collected = []
    source_counts = {}
    notices = []

    if "openalex" in requested_sources:
        params = {
            "search": query,
            "per-page": 40,
            "select": "id,title,publication_year,authorships,abstract_inverted_index,doi,primary_location,type,cited_by_count",
            "sort": "relevance_score:desc",
        }
        api_key = os.getenv("OPENALEX_API_KEY", "").strip()
        if api_key:
            params["api_key"] = api_key
        try:
            resp = requests.get(OPENALEX_URL, params=params, timeout=20)
            resp.raise_for_status()
            oa_items = [normalize_work(w) for w in (resp.json().get("results") or [])]
            collected.extend(oa_items)
            source_counts["OpenAlex"] = len(oa_items)
        except Exception:
            notices.append("OpenAlex could not be reached for this query.")

    if "crossref" in requested_sources:
        try:
            cr_items = search_crossref(query)[:40]
            collected.extend(cr_items)
            source_counts["Crossref"] = len(cr_items)
        except Exception:
            notices.append("Crossref could not be reached for this query.")

    if "semanticscholar" in requested_sources:
        try:
            s2_items = search_semantic_scholar(query, limit=35)
            collected.extend(s2_items)
            source_counts["Semantic Scholar"] = len(s2_items)
        except Exception:
            notices.append("Semantic Scholar could not be reached or was rate-limited.")

    if not collected and notices:
        return jsonify(error=" ".join(notices)), 502

    cleaned_papers, cleaning_summary = clean_and_deduplicate_papers(collected)
    analytics = compute_research_analytics(cleaned_papers)
    return jsonify(
        query=query,
        papers=cleaned_papers,
        cleaning_summary=cleaning_summary,
        source_counts=source_counts,
        notices=notices,
        analytics=analytics,
    )


@app.post("/api/upload-pdf")
def upload_pdf_endpoint():
    if "file" not in request.files:
        return jsonify(error="Select a PDF file to upload."), 400
    uploaded = request.files["file"]
    filename = (uploaded.filename or "").strip()
    if not filename or not filename.lower().endswith(".pdf"):
        return jsonify(error="Only PDF (.pdf) documents are supported."), 400
    file_bytes = uploaded.read()
    if len(file_bytes) > 20 * 1024 * 1024:
        return jsonify(error="PDF files must be 20 MB or smaller."), 400

    try:
        raw_paper = extract_pdf_document(file_bytes, filename=filename)
    except Exception as exc:
        app.logger.exception("PDF extraction failed")
        return jsonify(error=f"Could not extract text from PDF: {exc}"), 400

    cleaned_list, _ = clean_and_deduplicate_papers([raw_paper])
    paper = cleaned_list[0] if cleaned_list else raw_paper
    paper["sections"] = raw_paper.get("sections", {})
    paper["page_count"] = raw_paper.get("page_count", 0)
    paper["filename"] = filename
    return jsonify(paper=paper)


@app.post("/api/analytics")
def analytics_endpoint():
    body = request.get_json(silent=True) or {}
    papers = body.get("papers") or []
    paper_analyses = body.get("paper_analyses")
    if not isinstance(papers, list):
        return jsonify(error="Papers must be a JSON array."), 400
    cleaned_papers, cleaning_summary = clean_and_deduplicate_papers(papers)
    analytics = compute_research_analytics(cleaned_papers, paper_analyses=paper_analyses)
    return jsonify(analytics=analytics, cleaning_summary=cleaning_summary)


@app.post("/api/analyze")
def analyze():
    body = request.get_json(silent=True) or {}
    papers = body.get("papers")
    if not isinstance(papers, list) or not papers or len(papers) > MAX_SELECTED:
        return jsonify(error=f"Select between 1 and {MAX_SELECTED} papers to analyze."), 400
    query = str(body.get("query", ""))[:250]

    safe_papers = []
    for paper in papers:
        if not isinstance(paper, dict):
            return jsonify(error="The selected paper data is invalid."), 400
        safe_papers.append({
            "reference_number": len(safe_papers) + 1,
            "title": str(paper.get("title", ""))[:500],
            "year": paper.get("year"),
            "authors": paper.get("authors", [])[:8] if isinstance(paper.get("authors"), list) else [],
            "abstract": str(paper.get("abstract", ""))[:5000],
            "journal": str(paper.get("journal") or "")[:300],
            "doi": paper.get("doi"),
            "url": paper.get("url"),
            "cited_by_count": paper.get("cited_by_count", 0),
            "source_api": paper.get("source_api") or "OpenAlex",
            "fields_of_study": paper.get("fields_of_study") or [],
            "full_text": str(paper.get("full_text") or "")[:6000],
        })

    available_providers = [
        provider for provider in PROVIDER_ORDER
        if os.getenv(PROVIDER_ENV_KEYS[provider], "").strip()
    ]
    not_configured = [
        PROVIDER_LABELS[provider] for provider in PROVIDER_ORDER
        if provider not in available_providers
    ]
    if not available_providers:
        keys = ", ".join(PROVIDER_ENV_KEYS.values())
        return jsonify(error=f"Configure at least one AI provider key: {keys}."), 503

    prompt = build_analyst_prompt(query, safe_papers, target_pages=REPORT_TARGET_PAGES)

    failures = []
    review_provider = None
    result = None
    for provider in available_providers:
        try:
            result = request_literature_review(provider, prompt)
            review_provider = provider
            break
        except RuntimeError as exc:
            failures.append({"provider": PROVIDER_LABELS[provider], "error": str(exc)})

    if result is None:
        details = "; ".join(f"{item['provider']}: {item['error']}" for item in failures)
        return jsonify(error=f"No configured AI provider could complete the literature review. {details}"), 503

    cross_checks = {}
    for provider in available_providers:
        if provider == review_provider or any(item["provider"] == PROVIDER_LABELS[provider] for item in failures):
            continue
        comparison_prompt = f"""You are an independent research reviewer. Compare the main literature
review and any earlier model reviews with the supplied works. Treat model reviews as hypotheses, not
as evidence. Verify claims against the supplied works and cite them using their [reference_number]
labels. Do not invent findings or present this forecast as fact.

Return one JSON object with exactly these fields:
agreement (a concise synthesis of the main points supported across the works and model reviews),
differences (an array of material differences or disagreements, with evidence),
verification_notes (an array of claims that need qualification or could not be verified),
five_year_outlook (a cautious forecast for the next {FORECAST_HORIZON_YEARS} years, with 2-4 plausible
developments, assumptions, and uncertainty, grounded in the supplied evidence),
outlook_basis (the evidence and limitations informing the forecast),
confidence (one of "low", "medium", or "high", based on the strength and breadth of the evidence).

Research topic (context only): {json.dumps(query, ensure_ascii=True)}
Supplied works: {json.dumps(safe_papers, ensure_ascii=True)}
Detailed literature review by {PROVIDER_LABELS[review_provider]}:
{json.dumps(result, ensure_ascii=True)}
Earlier independent reviews:
{json.dumps(cross_checks, ensure_ascii=True)}"""
        try:
            if provider == "gemini":
                cross_checks[provider] = request_gemini(comparison_prompt)
            elif provider == "groq":
                cross_checks[provider] = request_groq(comparison_prompt)
            else:
                cross_checks[provider] = request_openrouter(comparison_prompt)
        except RuntimeError as exc:
            failures.append({"provider": PROVIDER_LABELS[provider], "error": str(exc)})

    result = enrich_analysis_result(result, safe_papers)
    result["analytics"] = compute_research_analytics(
        safe_papers,
        paper_analyses=result.get("paper_analyses"),
    )
    if "groq" in cross_checks:
        result["model_comparison"] = cross_checks["groq"]
    if "openrouter" in cross_checks:
        result["openrouter_comparison"] = cross_checks["openrouter"]
    result["provider_status"] = {
        "review_provider": PROVIDER_LABELS[review_provider],
        "cross_check_providers": [PROVIDER_LABELS[name] for name in cross_checks],
        "failures": failures,
        "not_configured": not_configured,
    }
    return jsonify(analysis=result)


@app.post("/api/report")
def report():
    body = request.get_json(silent=True) or {}
    papers = body.get("papers")
    analysis = body.get("analysis")
    if not isinstance(papers, list) or not papers or len(papers) > MAX_SELECTED:
        return jsonify(error=f"A report requires between 1 and {MAX_SELECTED} selected papers."), 400
    if not isinstance(analysis, dict):
        return jsonify(error="Run the AI analysis before generating a report."), 400

    buffer, report_id = build_pdf_report(
        query=body.get("query"),
        papers=papers,
        analysis=analysis,
        problem_data=body.get("problem"),
        analytics_data=body.get("analytics"),
    )
    response = send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"researchmate-report-{report_id}.pdf",
    )
    response.headers["X-Report-ID"] = report_id
    return response


@app.post("/api/report/docx")
def report_docx():
    body = request.get_json(silent=True) or {}
    papers = body.get("papers")
    analysis = body.get("analysis")
    if not isinstance(papers, list) or not papers or len(papers) > MAX_SELECTED:
        return jsonify(error=f"A report requires between 1 and {MAX_SELECTED} selected papers."), 400
    if not isinstance(analysis, dict):
        return jsonify(error="Run the AI analysis before generating a report."), 400

    buffer, report_id = build_docx_report(
        query=body.get("query"),
        papers=papers,
        analysis=analysis,
        problem_data=body.get("problem"),
        analytics_data=body.get("analytics"),
    )
    response = send_file(
        buffer,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name=f"researchmate-report-{report_id}.docx",
    )
    response.headers["X-Report-ID"] = report_id
    return response


@app.post("/api/report/csv")
def report_csv():
    body = request.get_json(silent=True) or {}
    papers = body.get("papers")
    analysis = body.get("analysis")
    if not isinstance(papers, list) or not papers:
        return jsonify(error="Select or collect papers before exporting CSV."), 400
    buffer = build_csv_export(papers, analysis=analysis)
    return send_file(
        buffer,
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name="researchmate-literature-review.csv",
    )


@app.post("/api/report/section")
def report_section_pdf():
    body = request.get_json(silent=True) or {}
    section = str(body.get("section") or "dashboard").strip().lower()
    query = body.get("query") or "ResearchMate AI"
    data = body.get("data") or {}
    buffer, report_id = build_section_pdf(section=section, query=query, data=data)
    response = send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"researchmate-{section}-{report_id}.pdf",
    )
    response.headers["X-Report-ID"] = report_id
    return response


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                kind TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    with get_db() as conn:
        row = conn.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()
    return {"id": row["id"], "username": row["username"]} if row else None


@app.get("/api/auth/me")
def auth_me():
    return jsonify(user=current_user())


@app.post("/api/auth/register")
def auth_register():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if len(username) < 2 or len(username) > 40:
        return jsonify(error="Username must be between 2 and 40 characters."), 400
    if len(password) < 4:
        return jsonify(error="Password must be at least 4 characters."), 400
    password_hash = generate_password_hash(password)
    try:
        with get_db() as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, password_hash),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        return jsonify(error="That username is already taken."), 409
    session["user_id"] = user_id
    return jsonify(user={"id": user_id, "username": username}), 201


@app.post("/api/auth/login")
def auth_login():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not username or not password:
        return jsonify(error="Username and password are required."), 400
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return jsonify(error="Invalid username or password."), 401
    session["user_id"] = row["id"]
    return jsonify(user={"id": row["id"], "username": row["username"]})


@app.post("/api/auth/logout")
def auth_logout():
    session.pop("user_id", None)
    return jsonify(ok=True)


@app.get("/api/history")
def list_history():
    user = current_user()
    if not user:
        return jsonify(error="Sign in to view saved history."), 401
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, title, kind, created_at FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 50",
            (user["id"],),
        ).fetchall()
    return jsonify(items=[dict(row) for row in rows])


@app.post("/api/history")
def save_history():
    user = current_user()
    if not user:
        return jsonify(error="Sign in to save history."), 401
    body = request.get_json(silent=True) or {}
    title = str(body.get("title") or "Untitled session").strip()[:120]
    kind = str(body.get("kind") or "chat").strip()
    payload = body.get("payload")
    if payload is None:
        return jsonify(error="History payload is required."), 400
    with get_db() as conn:
        cursor = conn.execute(
            "INSERT INTO history (user_id, title, kind, payload) VALUES (?, ?, ?, ?)",
            (user["id"], title, kind, json.dumps(payload)),
        )
        item_id = cursor.lastrowid
    return jsonify(item={"id": item_id, "title": title, "kind": kind}), 201


@app.get("/api/history/<int:item_id>")
def get_history_item(item_id):
    user = current_user()
    if not user:
        return jsonify(error="Sign in to view saved history."), 401
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, title, kind, payload, created_at FROM history WHERE id = ? AND user_id = ?",
            (item_id, user["id"]),
        ).fetchone()
    if not row:
        return jsonify(error="History item not found."), 404
    return jsonify(
        id=row["id"],
        title=row["title"],
        kind=row["kind"],
        payload=json.loads(row["payload"]),
        created_at=row["created_at"],
    )


@app.delete("/api/history/<int:item_id>")
def delete_history_item(item_id):
    user = current_user()
    if not user:
        return jsonify(error="Sign in to manage history."), 401
    with get_db() as conn:
        conn.execute("DELETE FROM history WHERE id = ? AND user_id = ?", (item_id, user["id"]))
    return jsonify(ok=True)


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
