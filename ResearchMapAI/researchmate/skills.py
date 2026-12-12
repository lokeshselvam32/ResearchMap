"""Essential academic research skills and strict research quality rules."""

ESSENTIAL_RESEARCH_SKILLS = [
    {
        "id": 1,
        "name": "Critical thinking",
        "explanation": "Questioning assumptions, evaluating strength of evidence, and separating correlation from causation.",
        "application": "Applied during Research Gap Identification and Interpretation to flag weak sample sizes and unverified claims.",
    },
    {
        "id": 2,
        "name": "Analytical thinking",
        "explanation": "Breaking complex research domains into structured problems, variables, methods, and outcomes.",
        "application": "Applied in Module 1 & 6 to decompose topics into domains, keywords, algorithms, and evaluation metrics.",
    },
    {
        "id": 3,
        "name": "Academic literature evaluation",
        "explanation": "Assessing source credibility, venue quality, citation impact, and methodological rigor.",
        "application": "Applied in Module 3 & 5 to score metadata completeness and prioritize peer-reviewed sources.",
    },
    {
        "id": 4,
        "name": "Information verification",
        "explanation": "Cross-checking claims, DOIs, authors, and dates directly against primary metadata.",
        "application": "Applied in Module 5 & Multi-Model Cross-Check to validate DOIs and prevent fabricated citations.",
    },
    {
        "id": 5,
        "name": "Data interpretation",
        "explanation": "Translating quantitative metrics and publication trends into clear, bounded academic insights.",
        "application": "Applied in Module 8 & 10 to explain descriptive statistics without overstating conclusions.",
    },
    {
        "id": 6,
        "name": "Research methodology understanding",
        "explanation": "Recognizing qualitative, quantitative, experimental, and computational study designs.",
        "application": "Applied in Module 6 & Step 6 to categorize study designs, datasets, and evaluation protocols.",
    },
    {
        "id": 7,
        "name": "Statistical reasoning",
        "explanation": "Computing distributions, central tendencies, and temporal trends accurately across corpora.",
        "application": "Applied in Module 8 to derive year trends, citation medians, and methodology frequencies.",
    },
    {
        "id": 8,
        "name": "Comparative analysis",
        "explanation": "Systematically contrasting algorithms, datasets, findings, and limitations across works.",
        "application": "Applied in Step 8 to build side-by-side methodology and dataset comparison tables.",
    },
    {
        "id": 9,
        "name": "Academic writing",
        "explanation": "Producing clear, objective, well-structured scholarly prose free of unsupported hype.",
        "application": "Applied in Module 12 to assemble structured academic reports with formal sections.",
    },
    {
        "id": 10,
        "name": "Citation management",
        "explanation": "Maintaining accurate provenance, reference numbers, DOI links, and APA 7 formatting.",
        "application": "Applied in Modules 3 & 12 to trace every claim to source papers and export APA 7 references.",
    },
    {
        "id": 11,
        "name": "Evidence-based decision-making",
        "explanation": "Grounding research directions and gap proposals strictly in documented limitations.",
        "application": "Applied in Module 11 to anchor candidate research gaps in explicit paper citations.",
    },
    {
        "id": 12,
        "name": "Problem-solving",
        "explanation": "Formulating actionable research questions, boundaries, and future study designs.",
        "application": "Applied in Modules 1, 2 & Step 12 to translate open gaps into structured research objectives.",
    },
]

ACADEMIC_QUALITY_RULES = [
    "Never invent research papers, authors, publication years, or DOIs.",
    "Never generate fabricated research findings.",
    "Use actual academic sources retrieved from OpenAlex, Crossref, Semantic Scholar, or user-uploaded PDFs.",
    "Link important claims to their source papers using reference numbers and DOI links.",
    "Clearly distinguish paper evidence from AI-generated interpretation.",
    'Mark unavailable information explicitly as "Not reported".',
    "Do not claim that a research gap is globally novel without sufficient literature verification; label them as candidate research gaps.",
    "Preserve the original meaning of academic findings.",
    "Respect copyright and publication access restrictions by analyzing only supplied abstracts, metadata, and user-provided PDFs.",
]
