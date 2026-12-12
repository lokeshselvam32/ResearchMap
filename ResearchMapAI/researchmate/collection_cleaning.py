"""Modules 4 & 5: Multi-source Data Collection, PDF Processing, and Data Cleaning."""

import re
from io import BytesIO

import requests
from pypdf import PdfReader

SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
SECTION_PATTERNS = [
    ("abstract", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?abstract\s*$")),
    ("introduction", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?(?:1\.?\s*)?introduction\s*$")),
    ("methodology", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?(?:methods?|methodology|materials?\s+and\s+methods?|experimental\s+setup|proposed\s+approach)\s*$")),
    ("results", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?(?:results?|experiments?|evaluation|findings)\s*$")),
    ("discussion", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?discussion\s*$")),
    ("limitations", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?(?:limitations?|threats\s+to\s+validity)\s*$")),
    ("conclusion", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?(?:conclusions?|future\s+work|summary)\s*$")),
    ("references", re.compile(r"(?im)^\s*(?:\d+\.?\s*)?(?:references|bibliography)\s*$")),
]


def clean_text(text):
    """Normalize whitespace and strip non-printable control characters."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(text))
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def normalize_doi(doi):
    """Extract canonical DOI identifier from a raw DOI or https://doi.org/ URL."""
    if not doi:
        return None
    value = str(doi).strip()
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value, flags=re.IGNORECASE)
    value = value.strip().rstrip(".")
    return value or None


def is_valid_doi(doi):
    """Validate whether a normalized DOI matches standard Crossref/IDF syntax."""
    normalized = normalize_doi(doi)
    if not normalized:
        return False
    return bool(DOI_PATTERN.match(normalized))


def normalize_author_name(name):
    """Normalize spacing and capitalization on an author display name."""
    if not name:
        return ""
    cleaned = re.sub(r"\s+", " ", str(name)).strip()
    return cleaned


def normalize_year(year):
    """Coerce publication year into a valid integer within reasonable bounds."""
    if year is None or year == "":
        return None
    try:
        yr = int(str(year).strip()[:4])
    except (ValueError, TypeError):
        return None
    if 1500 <= yr <= 2030:
        return yr
    return None


def normalize_semantic_scholar_work(work):
    """Map a Semantic Scholar API paper object to the unified paper schema."""
    authors = [
        normalize_author_name(a.get("name"))
        for a in (work.get("authors") or [])
        if isinstance(a, dict) and a.get("name")
    ]
    external_ids = work.get("externalIds") or {}
    doi = normalize_doi(external_ids.get("DOI"))
    fields = work.get("fieldsOfStudy") or []
    return {
        "id": work.get("paperId") or work.get("url") or "",
        "title": clean_text(work.get("title") or "Untitled work"),
        "year": normalize_year(work.get("year")),
        "authors": authors[:8],
        "abstract": clean_text(work.get("abstract") or ""),
        "doi": f"https://doi.org/{doi}" if doi else None,
        "url": work.get("url") or (f"https://doi.org/{doi}" if doi else ""),
        "journal": clean_text(work.get("venue") or "") or None,
        "type": "journal-article" if work.get("venue") else "scholarly-work",
        "cited_by_count": int(work.get("citationCount") or 0),
        "source_api": "Semantic Scholar",
        "fields_of_study": [str(f) for f in fields[:5]] if isinstance(fields, list) else [],
    }


def search_semantic_scholar(query, limit=40):
    """Retrieve scholarly papers from the Semantic Scholar Graph API."""
    params = {
        "query": query,
        "limit": min(max(1, limit), 100),
        "fields": "paperId,title,year,authors,abstract,externalIds,url,venue,citationCount,fieldsOfStudy",
    }
    response = requests.get(SEMANTIC_SCHOLAR_URL, params=params, timeout=20)
    response.raise_for_status()
    payload = response.json()
    data = payload.get("data")
    if not isinstance(data, list):
        raise RuntimeError("Semantic Scholar returned an unexpected response.")
    return [normalize_semantic_scholar_work(item) for item in data if isinstance(item, dict)]


def clean_and_deduplicate_papers(papers):
    """
    Module 5: Clean metadata, validate DOIs, remove duplicates, and flag incomplete records.

    Returns:
        tuple[list[dict], dict]: Cleaned unique papers and cleaning summary metrics.
    """
    seen_dois = set()
    seen_titles = set()
    cleaned = []
    duplicates_removed = 0
    invalid_dois = 0
    missing_counts = {
        "authors": 0,
        "year": 0,
        "abstract": 0,
        "doi": 0,
        "journal": 0,
    }

    for raw in papers or []:
        if not isinstance(raw, dict):
            continue
        title = clean_text(raw.get("title") or "")
        if not title or title.lower() == "untitled work":
            title = "Untitled work"

        year = normalize_year(raw.get("year"))
        raw_authors = raw.get("authors") if isinstance(raw.get("authors"), list) else []
        authors = [normalize_author_name(a) for a in raw_authors if normalize_author_name(a)][:8]
        abstract = clean_text(raw.get("abstract") or "")
        journal = clean_text(raw.get("journal") or "") or None

        raw_doi = raw.get("doi")
        doi_norm = normalize_doi(raw_doi)
        doi_valid = is_valid_doi(doi_norm) if doi_norm else False
        if doi_norm and not doi_valid:
            invalid_dois += 1

        # Deduplication key: normalized DOI first, then normalized title + year
        title_key = re.sub(r"[^a-z0-9]+", "", title.lower())
        dedup_title_key = f"{title_key}:{year or ''}"
        if doi_norm and doi_norm.lower() in seen_dois:
            duplicates_removed += 1
            continue
        if title_key and (title_key in seen_titles or dedup_title_key in seen_titles):
            duplicates_removed += 1
            continue

        if doi_norm:
            seen_dois.add(doi_norm.lower())
        if title_key:
            seen_titles.add(title_key)
            seen_titles.add(dedup_title_key)

        missing_fields = []
        if not authors:
            missing_fields.append("authors")
            missing_counts["authors"] += 1
        if year is None:
            missing_fields.append("year")
            missing_counts["year"] += 1
        if not abstract:
            missing_fields.append("abstract")
            missing_counts["abstract"] += 1
        if not doi_norm:
            missing_fields.append("doi")
            missing_counts["doi"] += 1
        if not journal:
            missing_fields.append("journal")
            missing_counts["journal"] += 1

        quality_score = max(0, 100 - len(missing_fields) * 20 - (10 if doi_norm and not doi_valid else 0))
        is_reliable = len(missing_fields) <= 2 and title != "Untitled work"

        cleaned.append({
            "id": raw.get("id") or "",
            "title": title,
            "year": year,
            "authors": authors,
            "abstract": abstract,
            "doi": f"https://doi.org/{doi_norm}" if doi_norm else None,
            "doi_valid": doi_valid,
            "url": raw.get("url") or (f"https://doi.org/{doi_norm}" if doi_norm else ""),
            "journal": journal,
            "type": raw.get("type") or "scholarly-work",
            "cited_by_count": int(raw.get("cited_by_count") or 0),
            "source_api": raw.get("source_api") or "OpenAlex",
            "fields_of_study": raw.get("fields_of_study") or [],
            "missing_fields": missing_fields,
            "quality_score": quality_score,
            "is_reliable": is_reliable,
            "full_text": clean_text(raw.get("full_text") or ""),
            "sections": raw.get("sections") or {},
        })

    summary = {
        "raw_count": len(papers or []),
        "cleaned_count": len(cleaned),
        "duplicates_removed": duplicates_removed,
        "invalid_dois": invalid_dois,
        "reliable_count": sum(1 for p in cleaned if p["is_reliable"]),
        "incomplete_count": sum(1 for p in cleaned if not p["is_reliable"]),
        "missing_counts": missing_counts,
    }
    return cleaned, summary


def split_academic_sections(text):
    """Detect standard academic paper sections from extracted PDF text."""
    lines = (text or "").splitlines()
    sections = {}
    current_section = "preamble"
    buffer = []

    for line in lines:
        matched_name = None
        for sec_name, pattern in SECTION_PATTERNS:
            if pattern.match(line.strip()):
                matched_name = sec_name
                break
        if matched_name:
            content = "\n".join(buffer).strip()
            if content:
                sections[current_section] = content[:12000]
            current_section = matched_name
            buffer = []
        else:
            buffer.append(line)

    tail = "\n".join(buffer).strip()
    if tail:
        sections[current_section] = tail[:12000]
    return sections


def extract_pdf_document(file_bytes, filename="uploaded.pdf"):
    """
    Step 5: Extract cleaned text, metadata hints, and sections from an uploaded PDF.
    """
    if not file_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    reader = PdfReader(BytesIO(file_bytes))
    page_texts = []
    for page in reader.pages:
        try:
            page_texts.append(page.extract_text() or "")
        except Exception:
            page_texts.append("")

    raw_text = "\n\n".join(page_texts)
    cleaned = clean_text(raw_text)
    sections = split_academic_sections(cleaned)

    meta = reader.metadata or {}
    meta_title = clean_text(getattr(meta, "title", None) or "")
    meta_author = clean_text(getattr(meta, "author", None) or "")

    # Fallback title from first non-empty line
    first_lines = [line.strip() for line in cleaned.splitlines() if len(line.strip()) > 8]
    inferred_title = meta_title or (first_lines[0][:200] if first_lines else filename)
    abstract_text = sections.get("abstract") or cleaned[:1200]

    doi_match = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", cleaned)
    detected_doi = normalize_doi(doi_match.group(0)) if doi_match else None
    year_match = re.search(r"\b(19\d{2}|20[0-2]\d)\b", cleaned[:2500])
    detected_year = int(year_match.group(1)) if year_match else None

    authors = [normalize_author_name(a) for a in re.split(r"[,;]", meta_author) if normalize_author_name(a)]

    paper_record = {
        "id": f"pdf:{filename}",
        "title": inferred_title,
        "year": detected_year,
        "authors": authors[:8],
        "abstract": abstract_text[:3000],
        "doi": f"https://doi.org/{detected_doi}" if detected_doi else None,
        "doi_valid": is_valid_doi(detected_doi) if detected_doi else False,
        "url": "",
        "journal": "Uploaded PDF Document",
        "type": "uploaded-pdf",
        "cited_by_count": 0,
        "source_api": "PDF Upload",
        "fields_of_study": [],
        "full_text": cleaned[:40000],
        "sections": {k: v for k, v in sections.items() if k != "preamble"},
        "page_count": len(reader.pages),
        "filename": filename,
    }
    return paper_record
