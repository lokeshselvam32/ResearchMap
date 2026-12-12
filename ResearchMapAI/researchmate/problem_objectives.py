"""Modules 1 & 2: Research Problem Identification and Research Objectives."""

import json
import re

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how",
    "in", "into", "is", "it", "of", "on", "or", "that", "the", "this", "to",
    "using", "with", "study", "research", "analysis", "based",
}


def extract_keywords_heuristic(topic):
    """Extract clean keyword phrases from a topic string."""
    tokens = [
        word.strip(".,;:!?()[]{}\"'")
        for word in re.split(r"\s+", (topic or "").strip())
    ]
    keywords = [w for w in tokens if len(w) > 2 and w.lower() not in STOPWORDS]
    deduped = []
    seen = set()
    for kw in keywords:
        low = kw.lower()
        if low not in seen:
            seen.add(low)
            deduped.append(kw)
    if topic and topic.strip() and topic.strip().lower() not in seen:
        deduped.insert(0, topic.strip())
    return deduped[:8] or ["Academic research"]


def heuristic_problem_and_objectives(topic):
    """Deterministic fallback framing when AI providers are unconfigured or offline."""
    clean_topic = (topic or "").strip() or "Selected Academic Topic"
    keywords = extract_keywords_heuristic(clean_topic)
    return {
        "topic": clean_topic,
        "domain": "Interdisciplinary Academic Research",
        "keywords": keywords,
        "research_problem": (
            f"Existing literature on {clean_topic} is distributed across heterogeneous methodologies, "
            f"datasets, and evaluation protocols, making it difficult to synthesize consistent findings "
            f"and pinpoint verified underexplored gaps."
        ),
        "scope": (
            f"Peer-reviewed journal articles, conference proceedings, and user-supplied manuscripts "
            f"directly addressing {clean_topic}, evaluated using verifiable metadata and abstracts."
        ),
        "boundaries": [
            "Include works retrieved from OpenAlex, Crossref, Semantic Scholar, or uploaded PDFs.",
            "Exclude records lacking verifiable titles or traceable evidence.",
            "Mark unreported methodological details explicitly as 'Not reported'.",
        ],
        "primary_objective": (
            f"Systematically collect, clean, compare, and synthesize scholarly evidence on {clean_topic} "
            f"to establish verifiable patterns and candidate research gaps."
        ),
        "secondary_objectives": [
            f"Identify dominant research methodologies, algorithms, and datasets applied to {clean_topic}.",
            "Evaluate metadata quality, publication trends, and citation distributions across the corpus.",
            "Compare converging findings and methodological disagreements across primary studies.",
            "Formulate evidence-backed candidate research gaps and future investigation directions.",
        ],
        "research_questions": [
            f"RQ1: What primary methodologies and technologies dominate current research on {clean_topic}?",
            f"RQ2: Which datasets, evaluation metrics, and benchmarks are most frequently used in {clean_topic} studies?",
            f"RQ3: What recurring limitations and methodological discrepancies appear across existing works?",
            f"RQ4: Which underexplored candidate research gaps merit rigorous future investigation?",
        ],
        "generation_mode": "Structured baseline framing (AI enhancement available when provider keys are active)",
    }


def build_problem_and_objectives(topic, call_provider_fn=None):
    """
    Modules 1 & 2: Identify the research problem, domain, keywords, scope,
    primary/secondary objectives, and research questions for a topic.
    """
    clean_topic = (topic or "").strip()
    if not clean_topic:
        raise ValueError("Enter a research topic to identify the problem and objectives.")

    baseline = heuristic_problem_and_objectives(clean_topic)
    if not call_provider_fn:
        return baseline

    prompt = f"""You are a Senior Academic Research Analyst and Research Methodology Expert.
For the research topic below, perform Research Problem Identification (Module 1) and
Research Objectives formulation (Module 2) following rigorous academic standards.

Return one JSON object with exactly these keys:
- domain: concise academic discipline and subdomain (string)
- keywords: array of 6-10 relevant academic search keywords/phrases (array of strings)
- research_problem: clear, formal 2-3 sentence problem statement grounded in the topic (string)
- scope: concise description of thematic and methodological scope (string)
- boundaries: array of 3-4 inclusion/exclusion boundary rules (array of strings)
- primary_objective: single primary research objective directly connected to the problem (string)
- secondary_objectives: array of 4 measurable secondary objectives (array of strings)
- research_questions: array of 4 specific academic research questions labeled RQ1..RQ4 (array of strings)

Research topic: {json.dumps(clean_topic, ensure_ascii=True)}"""

    try:
        ai_data = call_provider_fn(prompt)
        if not isinstance(ai_data, dict):
            return baseline
        return {
            "topic": clean_topic,
            "domain": str(ai_data.get("domain") or baseline["domain"]),
            "keywords": ai_data.get("keywords") if isinstance(ai_data.get("keywords"), list) and ai_data["keywords"] else baseline["keywords"],
            "research_problem": str(ai_data.get("research_problem") or baseline["research_problem"]),
            "scope": str(ai_data.get("scope") or baseline["scope"]),
            "boundaries": ai_data.get("boundaries") if isinstance(ai_data.get("boundaries"), list) and ai_data["boundaries"] else baseline["boundaries"],
            "primary_objective": str(ai_data.get("primary_objective") or baseline["primary_objective"]),
            "secondary_objectives": ai_data.get("secondary_objectives") if isinstance(ai_data.get("secondary_objectives"), list) and ai_data["secondary_objectives"] else baseline["secondary_objectives"],
            "research_questions": ai_data.get("research_questions") if isinstance(ai_data.get("research_questions"), list) and ai_data["research_questions"] else baseline["research_questions"],
            "generation_mode": "AI-assisted academic framing (interpretive; review against your research goal)",
        }
    except Exception:
        return baseline
