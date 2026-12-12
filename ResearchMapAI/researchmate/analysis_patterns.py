"""Modules 3, 6, 7, 10, 11: Literature Review, Data Analysis, Patterns, Interpretation & Gaps."""

import json


def format_apa7_author_list(authors):
    """Format a list of author display names into APA 7 style."""
    if not authors:
        return "Author not reported"
    formatted = []
    for name in authors[:20]:
        parts = str(name).strip().split()
        if len(parts) == 1:
            formatted.append(parts[0])
        elif len(parts) > 1:
            surname = parts[-1]
            initials = " ".join(f"{p[0].upper()}." for p in parts[:-1] if p)
            formatted.append(f"{surname}, {initials}")
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) <= 20:
        return ", ".join(formatted[:-1]) + ", & " + formatted[-1]
    return ", ".join(formatted[:19]) + ", ... " + formatted[-1]


def format_apa7_citation(paper):
    """Build an APA 7th edition reference string from verified paper metadata."""
    authors_str = format_apa7_author_list(paper.get("authors") or [])
    year = paper.get("year")
    year_str = f"({year})" if year else "(n.d.)"
    title = str(paper.get("title") or "Untitled work").strip().rstrip(".")
    journal = str(paper.get("journal") or "").strip()
    source_link = paper.get("doi") or paper.get("url") or ""
    if source_link and not str(source_link).startswith("http"):
        source_link = f"https://doi.org/{source_link}"

    parts = [f"{authors_str} {year_str}. {title}."]
    if journal:
        parts.append(f"{journal}.")
    if source_link:
        parts.append(source_link)
    return " ".join(parts)


def normalize_paper_analysis_item(raw_item, fallback_paper, ref_num):
    """Ensure every required per-paper field is present and defaults unavailable data to 'Not reported'."""
    raw = raw_item if isinstance(raw_item, dict) else {}

    def _str_or_not_reported(key):
        val = raw.get(key)
        if val is None:
            return "Not reported"
        text = str(val).strip()
        return text if text else "Not reported"

    def _list_or_not_reported(key):
        val = raw.get(key)
        if isinstance(val, list):
            cleaned = [str(x).strip() for x in val if str(x).strip()]
            return cleaned if cleaned else ["Not reported"]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        return ["Not reported"]

    return {
        "reference_number": ref_num,
        "title": fallback_paper.get("title") or "Untitled work",
        "authors": fallback_paper.get("authors") or [],
        "year": fallback_paper.get("year"),
        "doi_or_url": fallback_paper.get("doi") or fallback_paper.get("url") or "Not reported",
        "apa7_citation": format_apa7_citation(fallback_paper),
        "objectives": _str_or_not_reported("objectives"),
        "problem_statement": _str_or_not_reported("problem_statement"),
        "methodology": _str_or_not_reported("methodology"),
        "algorithms": _list_or_not_reported("algorithms"),
        "datasets": _list_or_not_reported("datasets"),
        "evaluation_metrics": _list_or_not_reported("evaluation_metrics"),
        "results": _str_or_not_reported("results"),
        "limitations": _str_or_not_reported("limitations"),
        "future_scope": _str_or_not_reported("future_scope"),
    }


def build_analyst_prompt(query, safe_papers, target_pages=30):
    """Construct the structured Academic Research Analyst prompt preserving strict quality rules."""
    return f"""You are a Senior Academic Research Analyst, Research Methodology Expert, and cross-disciplinary research literature review assistant.
Analyze ONLY the supplied research works below. Use the research topic only as subject context.

STRICT ACADEMIC QUALITY RULES:
1. Never invent research papers, authors, publication years, DOIs, or fabricated results.
2. Cite supplied works strictly using their [reference_number] labels.
3. Mark any information not explicitly present in the supplied abstracts/text as "Not reported".
4. Clearly distinguish direct paper evidence from AI-generated interpretation.
5. Never claim a research gap is globally novel; describe it as a candidate research gap grounded in the supplied papers.

Create a thorough synthesis targeting up to {target_pages} PDF pages when evidence depth permits (do not pad or repeat content; explain evidence limitations when metadata is brief).

Return ONE JSON object with these exact top-level keys:
- overview: detailed synthesis of the field and supplied evidence, separating verified evidence from interpretive notes (string).
- categories: 4-8 thematic clusters, each an object with: name (string), focus (string), paper_titles (array of strings), synthesis (string with [reference_number] citations).
- timeline: 4-12 chronological developments, each an object with: year (integer or null), development (string), paper_titles (array of supplied titles).
- paper_analyses: array containing one object per supplied work in order, each with:
  reference_number (integer), objectives (string or "Not reported"), problem_statement (string or "Not reported"),
  methodology (string or "Not reported"), algorithms (array of strings or ["Not reported"]),
  datasets (array of strings or ["Not reported"]), evaluation_metrics (array of strings or ["Not reported"]),
  results (string or "Not reported"), limitations (string or "Not reported"), future_scope (string or "Not reported").
- comparative_analysis: object with:
  methodology_comparison (string), dataset_comparison (string),
  similarities (array of strings), differences (array of strings), cross_paper_limitations (array of strings).
- patterns: object with:
  frequent_methods (array of strings), popular_algorithms (array of strings),
  publication_trends (string), common_topics (array of strings), underexplored_areas (array of strings).
- interpretation: object with:
  plain_language_summary (string), statistical_interpretation (string),
  evidence_vs_interpretation_note (string), methodological_cautions (array of strings).
- candidate_gaps: 4-10 objects, each with:
  gap (string), supporting_references (array of [reference_number] or titles),
  evidence_basis (string), uncertainty_note (string), future_direction (string).
- gaps: array of 4-10 concise summary strings corresponding to candidate_gaps.
- comparison: detailed comparative perspective narrative comparing approaches, datasets, metrics, and limitations (string).
- recommendations: array of 4-6 actionable future research directions grounded in the supplied limitations (array of strings).

Research topic (context only): {json.dumps(query, ensure_ascii=True)}
Supplied works: {json.dumps(safe_papers, ensure_ascii=True)}"""


def enrich_analysis_result(raw_result, safe_papers):
    """Normalize and complete all ResearchMate AI analyst structures on an AI response."""
    result = dict(raw_result) if isinstance(raw_result, dict) else {}

    raw_paper_analyses = result.get("paper_analyses") if isinstance(result.get("paper_analyses"), list) else []
    by_ref = {}
    for entry in raw_paper_analyses:
        if isinstance(entry, dict) and entry.get("reference_number") is not None:
            by_ref[entry["reference_number"]] = entry

    normalized_papers = []
    for idx, paper in enumerate(safe_papers, start=1):
        raw_entry = by_ref.get(idx) or (raw_paper_analyses[idx - 1] if idx - 1 < len(raw_paper_analyses) else {})
        normalized_papers.append(normalize_paper_analysis_item(raw_entry, paper, idx))

    result["paper_analyses"] = normalized_papers
    result["literature_review_table"] = [
        {
            "reference_number": p["reference_number"],
            "title": p["title"],
            "authors": ", ".join(p["authors"]) if p["authors"] else "Not reported",
            "year": p["year"] if p["year"] is not None else "Not reported",
            "objective": p["objectives"],
            "methodology": p["methodology"],
            "algorithms": ", ".join(p["algorithms"]),
            "datasets": ", ".join(p["datasets"]),
            "results": p["results"],
            "limitations": p["limitations"],
            "doi_or_url": p["doi_or_url"],
            "apa7_citation": p["apa7_citation"],
        }
        for p in normalized_papers
    ]

    comp = result.get("comparative_analysis") if isinstance(result.get("comparative_analysis"), dict) else {}
    result["comparative_analysis"] = {
        "methodology_comparison": comp.get("methodology_comparison") or result.get("comparison") or "Not reported",
        "dataset_comparison": comp.get("dataset_comparison") or "Not reported",
        "similarities": comp.get("similarities") if isinstance(comp.get("similarities"), list) else [],
        "differences": comp.get("differences") if isinstance(comp.get("differences"), list) else [],
        "cross_paper_limitations": comp.get("cross_paper_limitations") if isinstance(comp.get("cross_paper_limitations"), list) else [],
    }

    patterns = result.get("patterns") if isinstance(result.get("patterns"), dict) else {}
    result["patterns"] = {
        "frequent_methods": patterns.get("frequent_methods") if isinstance(patterns.get("frequent_methods"), list) else [],
        "popular_algorithms": patterns.get("popular_algorithms") if isinstance(patterns.get("popular_algorithms"), list) else [],
        "publication_trends": patterns.get("publication_trends") or "Not reported",
        "common_topics": patterns.get("common_topics") if isinstance(patterns.get("common_topics"), list) else [],
        "underexplored_areas": patterns.get("underexplored_areas") if isinstance(patterns.get("underexplored_areas"), list) else [],
    }

    interp = result.get("interpretation") if isinstance(result.get("interpretation"), dict) else {}
    result["interpretation"] = {
        "plain_language_summary": interp.get("plain_language_summary") or result.get("overview") or "Not reported",
        "statistical_interpretation": interp.get("statistical_interpretation") or "Descriptive corpus metrics accompany this synthesis in Research Analytics.",
        "evidence_vs_interpretation_note": interp.get("evidence_vs_interpretation_note") or (
            "Paper titles, authors, years, DOIs, and abstracts reflect retrieved source records; "
            "thematic clustering, comparative commentary, and candidate gaps are AI-generated interpretations."
        ),
        "methodological_cautions": interp.get("methodological_cautions") if isinstance(interp.get("methodological_cautions"), list) else [],
    }

    candidate_gaps = result.get("candidate_gaps") if isinstance(result.get("candidate_gaps"), list) else []
    if not candidate_gaps and isinstance(result.get("gaps"), list):
        candidate_gaps = [
            {
                "gap": str(g),
                "supporting_references": [],
                "evidence_basis": "Derived from limitations observed in the selected corpus.",
                "uncertainty_note": "Candidate gap only; further exhaustive database verification is required before claiming global novelty.",
                "future_direction": "Design a targeted comparative or empirical follow-up study.",
            }
            for g in result["gaps"]
            if str(g).strip()
        ]
    result["candidate_gaps"] = candidate_gaps
    if not result.get("gaps"):
        result["gaps"] = [g.get("gap", "") for g in candidate_gaps if isinstance(g, dict) and g.get("gap")]

    if not isinstance(result.get("recommendations"), list):
        result["recommendations"] = []

    result["apa7_references"] = [p["apa7_citation"] for p in normalized_papers]
    return result
