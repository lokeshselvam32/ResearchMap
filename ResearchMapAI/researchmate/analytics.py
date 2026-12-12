"""Modules 8 & 9: Statistical Analysis and Chart-Ready Data Visualization."""

from collections import Counter
import re
import statistics

METHODOLOGY_KEYWORDS = {
    "Machine Learning / Deep Learning": re.compile(r"\b(deep learning|neural network|transformer|cnn|rnn|lstm|bert|gpt|random forest|svm|xgboost|machine learning|classification|regression)\b", re.I),
    "Systematic Review / Survey": re.compile(r"\b(systematic review|literature review|meta-analysis|survey|scoping review|prisma)\b", re.I),
    "Experimental / Empirical": re.compile(r"\b(experiment|randomized|controlled trial|ablation|empirical|benchmark|evaluation)\b", re.I),
    "Qualitative / Case Study": re.compile(r"\b(qualitative|interview|ethnograph|case study|thematic analysis|focus group)\b", re.I),
    "Statistical / Quantitative Modeling": re.compile(r"\b(regression|anova|bayesian|statistical|monte carlo|simulation|time series)\b", re.I),
    "Framework / System Design": re.compile(r"\b(framework|architecture|prototype|pipeline|platform|ontology)\b", re.I),
}

ALGORITHM_KEYWORDS = [
    "Transformer", "BERT", "GPT", "LLM", "CNN", "LSTM", "Random Forest",
    "SVM", "XGBoost", "K-Means", "PCA", "Graph Neural Network", "Reinforcement Learning",
    "Logistic Regression", "Decision Tree", "Naive Bayes", "ARIMA",
]


def _extract_heuristic_methods(paper):
    text = f"{paper.get('title', '')} {paper.get('abstract', '')}"
    found = [label for label, pat in METHODOLOGY_KEYWORDS.items() if pat.search(text)]
    return found or ["General / Unspecified"]


def _extract_heuristic_algorithms(paper):
    text = f"{paper.get('title', '')} {paper.get('abstract', '')}"
    found = []
    for algo in ALGORITHM_KEYWORDS:
        if re.search(rf"\b{re.escape(algo)}\b", text, re.I):
            found.append(algo)
    return found


def compute_research_analytics(papers, paper_analyses=None):
    """
    Modules 8 & 9: Compute descriptive statistics, trends, methodology/algorithm frequencies,
    and chart-ready datasets from cleaned papers and optional per-paper AI analyses.
    """
    papers = [p for p in (papers or []) if isinstance(p, dict)]
    total = len(papers)
    if total == 0:
        return {
            "descriptive_stats": {
                "total_papers": 0,
                "reliable_papers": 0,
                "completeness_rate": 0.0,
                "total_citations": 0,
                "mean_citations": 0.0,
                "median_citations": 0.0,
                "max_citations": 0,
                "year_min": None,
                "year_max": None,
                "year_median": None,
            },
            "year_distribution": [],
            "methodology_distribution": [],
            "algorithm_distribution": [],
            "domain_distribution": [],
            "source_distribution": [],
            "charts": {},
        }

    years = sorted(int(p["year"]) for p in papers if isinstance(p.get("year"), int))
    citations = [int(p.get("cited_by_count") or 0) for p in papers]
    reliable_count = sum(1 for p in papers if p.get("is_reliable", True))

    year_counts = Counter(years)
    year_distribution = [{"label": str(yr), "count": year_counts[yr]} for yr in sorted(year_counts)]

    method_counter = Counter()
    algo_counter = Counter()
    domain_counter = Counter()
    source_counter = Counter()

    analyses_by_title = {}
    if isinstance(paper_analyses, list):
        for item in paper_analyses:
            if isinstance(item, dict) and item.get("title"):
                analyses_by_title[item["title"].strip().lower()] = item

    for paper in papers:
        source_counter[paper.get("source_api") or "OpenAlex"] += 1

        fields = paper.get("fields_of_study") or []
        if fields:
            for field in fields[:2]:
                domain_counter[str(field)] += 1
        elif paper.get("journal"):
            domain_counter[str(paper["journal"])[:45]] += 1
        else:
            domain_counter["Unspecified Domain"] += 1

        analysis_entry = analyses_by_title.get((paper.get("title") or "").strip().lower())
        if analysis_entry and analysis_entry.get("methodology") and analysis_entry["methodology"] != "Not reported":
            method_counter[str(analysis_entry["methodology"])[:48]] += 1
        else:
            for method in _extract_heuristic_methods(paper):
                method_counter[method] += 1

        if analysis_entry and isinstance(analysis_entry.get("algorithms"), list):
            for algo in analysis_entry["algorithms"]:
                if algo and str(algo).lower() != "not reported":
                    algo_counter[str(algo)] += 1
        else:
            for algo in _extract_heuristic_algorithms(paper):
                algo_counter[algo] += 1

    methodology_distribution = [{"label": k, "count": v} for k, v in method_counter.most_common(10)]
    algorithm_distribution = [{"label": k, "count": v} for k, v in algo_counter.most_common(10)]
    domain_distribution = [{"label": k, "count": v} for k, v in domain_counter.most_common(8)]
    source_distribution = [{"label": k, "count": v} for k, v in source_counter.most_common()]

    descriptive_stats = {
        "total_papers": total,
        "reliable_papers": reliable_count,
        "completeness_rate": round((reliable_count / total) * 100, 1),
        "total_citations": sum(citations),
        "mean_citations": round(statistics.mean(citations), 1) if citations else 0.0,
        "median_citations": round(statistics.median(citations), 1) if citations else 0.0,
        "max_citations": max(citations) if citations else 0,
        "year_min": min(years) if years else None,
        "year_max": max(years) if years else None,
        "year_median": int(statistics.median(years)) if years else None,
    }

    charts = {
        "publication_trend_line": {
            "type": "line",
            "labels": [item["label"] for item in year_distribution],
            "values": [item["count"] for item in year_distribution],
        },
        "methodology_bar": {
            "type": "bar",
            "labels": [item["label"] for item in methodology_distribution],
            "values": [item["count"] for item in methodology_distribution],
        },
        "domain_pie": {
            "type": "pie",
            "labels": [item["label"] for item in domain_distribution],
            "values": [item["count"] for item in domain_distribution],
        },
        "algorithm_bar": {
            "type": "bar",
            "labels": [item["label"] for item in algorithm_distribution],
            "values": [item["count"] for item in algorithm_distribution],
        },
    }

    return {
        "descriptive_stats": descriptive_stats,
        "year_distribution": year_distribution,
        "methodology_distribution": methodology_distribution,
        "algorithm_distribution": algorithm_distribution,
        "domain_distribution": domain_distribution,
        "source_distribution": source_distribution,
        "charts": charts,
    }
