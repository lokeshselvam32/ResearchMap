"""Module 12: Structured Academic Report Preparation (PDF, DOCX, CSV, APA 7)."""

import csv
from io import BytesIO, StringIO
import re
import uuid
from xml.sax.saxutils import escape

from docx import Document as DocxDocument
from docx.shared import Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from researchmate.analysis_patterns import format_apa7_citation


def pdf_text(value):
    """Sanitize text for ReportLab XML paragraphs while supporting basic markdown bold/headings."""
    text = str(value or "")
    text = text.encode("latin-1", "replace").decode("latin-1")
    text = escape(text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"<b>\2</b>", text)
    text = re.sub(r"(?m)^#{1,3}\s+(.+)$", r"<b>\1</b>", text)
    return text.replace("\n", "<br/>")


def _draw_report_page(report_id):
    def _draw(canvas_obj, document):
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 8.5)
        canvas_obj.setFillColor(colors.HexColor("#5f6368"))
        canvas_obj.drawString(document.leftMargin, 0.45 * inch, f"ResearchMate AI  |  Report ID: {report_id}")
        canvas_obj.drawRightString(
            letter[0] - document.rightMargin,
            0.45 * inch,
            f"Page {canvas_obj.getPageNumber()}",
        )
        canvas_obj.restoreState()

    return _draw


def build_pdf_report(query, papers, analysis, problem_data=None, analytics_data=None, report_id=None):
    """Build a properly aligned multi-section academic PDF report."""
    report_id = report_id or f"RM-{uuid.uuid4().hex.upper()}"
    topic_value = str(query or "Research topic not specified").strip()[:250]
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        title=f"ResearchMate AI Report: {topic_value}",
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
    )

    styles = getSampleStyleSheet()
    styles["Title"].alignment = TA_LEFT
    styles["Title"].fontName = "Helvetica-Bold"
    styles["Title"].fontSize = 24
    styles["Title"].leading = 28
    styles["Title"].textColor = colors.HexColor("#1f1f1f")
    styles["Title"].spaceAfter = 6

    styles["BodyText"].alignment = TA_LEFT
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 14.5
    styles["BodyText"].textColor = colors.HexColor("#3c4043")
    styles["BodyText"].spaceAfter = 6

    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        alignment=TA_JUSTIFY,
        fontSize=10,
        leading=14.5,
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="ReportSection",
        parent=styles["Heading1"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=14.5,
        leading=19,
        textColor=colors.HexColor("#1a73e8"),
        spaceBefore=16,
        spaceAfter=8,
        keepWithNext=True,
    ))
    styles.add(ParagraphStyle(
        name="ReportSubsection",
        parent=styles["Heading2"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1f1f1f"),
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True,
    ))
    styles.add(ParagraphStyle(
        name="ReportContents",
        parent=styles["BodyText"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=15,
        spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="TableCell",
        parent=styles["BodyText"],
        alignment=TA_LEFT,
        fontSize=8.2,
        leading=11,
        spaceAfter=0,
    ))

    topic = pdf_text(topic_value)
    problem = problem_data if isinstance(problem_data, dict) else {}
    analytics = analytics_data if isinstance(analytics_data, dict) else {}
    desc_stats = analytics.get("descriptive_stats") or {}

    review_sections = [
        (provider, analysis.get(key))
        for provider, key in (
            ("Groq", "model_comparison"),
            ("OpenRouter", "openrouter_comparison"),
        )
        if isinstance(analysis.get(key), dict)
    ]

    story = [
        Spacer(1, 0.65 * inch),
        Paragraph("RESEARCHMATE AI — ACADEMIC RESEARCH REPORT", styles["Title"]),
        Spacer(1, 14),
        Paragraph("RESEARCH TOPIC", styles["ReportSubsection"]),
        Paragraph(topic, styles["ReportSection"]),
        Paragraph(f"<b>Report ID:</b> {report_id}", styles["BodyText"]),
        Paragraph(f"<b>Corpus Size:</b> {len(papers)} selected works.", styles["BodyText"]),
    ]

    provider_status = analysis.get("provider_status")
    if isinstance(provider_status, dict):
        cross_check_providers = provider_status.get("cross_check_providers", [])
        status_parts = [f"Primary synthesis by {provider_status.get('review_provider', 'unknown')}."]
        if isinstance(cross_check_providers, list) and cross_check_providers:
            status_parts.append(f"Cross-checked by {', '.join(cross_check_providers)}.")
        for failure in provider_status.get("failures", []):
            if isinstance(failure, dict):
                status_parts.append(f"{failure.get('provider', 'Provider')} unavailable: {failure.get('error', '')}")
        story.append(Paragraph(pdf_text(" ".join(status_parts)), styles["BodyText"]))

    story.extend([
        Spacer(1, 12),
        Paragraph(
            "Evidence Integrity Notice: Paper metadata, citations, and abstracts are derived strictly from retrieved "
            "academic records or user-uploaded PDFs. Thematic clustering, interpretations, and candidate gaps are "
            "AI-assisted syntheses and must be verified against the original publications.",
            styles["BodyText"],
        ),
        PageBreak(),
        Paragraph("TABLE OF CONTENTS", styles["ReportSection"]),
        Spacer(1, 6),
        Paragraph("1. INTRODUCTION", styles["ReportContents"]),
        Paragraph("2. RESEARCH PROBLEM", styles["ReportContents"]),
        Paragraph("3. RESEARCH OBJECTIVES & QUESTIONS", styles["ReportContents"]),
        Paragraph("4. LITERATURE REVIEW & SUMMARY TABLE", styles["ReportContents"]),
        Paragraph("5. RESEARCH METHODOLOGY", styles["ReportContents"]),
        Paragraph("6. COMPARATIVE ANALYSIS", styles["ReportContents"]),
        Paragraph("7. CANDIDATE RESEARCH GAPS", styles["ReportContents"]),
        Paragraph("8. FINDINGS & STATISTICAL ANALYTICS", styles["ReportContents"]),
        Paragraph("9. CONCLUSION & RECOMMENDATIONS", styles["ReportContents"]),
        Paragraph("10. REFERENCES (APA 7)", styles["ReportContents"]),
        PageBreak(),
    ])

    # 1. Introduction
    story.append(Paragraph("1. INTRODUCTION", styles["ReportSection"]))
    story.append(Paragraph(pdf_text(analysis.get("overview", "No overview provided.")), styles["ReportBody"]))

    # 2. Research Problem
    story.append(Paragraph("2. RESEARCH PROBLEM", styles["ReportSection"]))
    story.append(Paragraph(
        f"<b>Domain:</b> {pdf_text(problem.get('domain') or 'Interdisciplinary Academic Research')}",
        styles["ReportBody"],
    ))
    story.append(Paragraph(
        pdf_text(problem.get("research_problem") or f"Systematic synthesis of scholarly works on {topic_value}."),
        styles["ReportBody"],
    ))
    if problem.get("keywords"):
        story.append(Paragraph(
            f"<b>Keywords:</b> {pdf_text(', '.join(str(k) for k in problem['keywords']))}",
            styles["ReportBody"],
        ))
    if problem.get("scope"):
        story.append(Paragraph(f"<b>Scope:</b> {pdf_text(problem['scope'])}", styles["ReportBody"]))

    # 3. Research Objectives
    story.append(Paragraph("3. RESEARCH OBJECTIVES & QUESTIONS", styles["ReportSection"]))
    story.append(Paragraph(
        f"<b>Primary Objective:</b> {pdf_text(problem.get('primary_objective') or f'Synthesize verifiable academic evidence on {topic_value}.')}",
        styles["ReportBody"],
    ))
    for obj in problem.get("secondary_objectives") or []:
        story.append(Paragraph(f"• {pdf_text(obj)}", styles["ReportBody"]))
    if problem.get("research_questions"):
        story.append(Paragraph("3.1 Target Research Questions", styles["ReportSubsection"]))
        for rq in problem["research_questions"]:
            story.append(Paragraph(f"• {pdf_text(rq)}", styles["ReportBody"]))

    # 4. Literature Review & Table
    story.append(Paragraph("4. LITERATURE REVIEW", styles["ReportSection"]))
    for index, category in enumerate(analysis.get("categories") or [], start=1):
        if isinstance(category, dict):
            story.append(Paragraph(f"4.{index} {pdf_text(category.get('name'))}", styles["ReportSubsection"]))
            if category.get("focus"):
                story.append(Paragraph(f"<b>Focus:</b> {pdf_text(category.get('focus'))}", styles["ReportBody"]))
            if category.get("synthesis"):
                story.append(Paragraph(pdf_text(category["synthesis"]), styles["ReportBody"]))
            titles = category.get("paper_titles")
            if isinstance(titles, list) and titles:
                story.append(Paragraph(
                    f"<b>Related works:</b> {pdf_text('; '.join(str(t) for t in titles))}",
                    styles["BodyText"],
                ))

    review_table_rows = analysis.get("literature_review_table") or []
    if review_table_rows:
        story.append(Paragraph("4.A Structured Literature Review Table", styles["ReportSubsection"]))
        table_data = [[
            Paragraph("<b>#</b>", styles["TableCell"]),
            Paragraph("<b>Title &amp; Year</b>", styles["TableCell"]),
            Paragraph("<b>Methodology</b>", styles["TableCell"]),
            Paragraph("<b>Datasets / Algorithms</b>", styles["TableCell"]),
            Paragraph("<b>Key Results / Limitations</b>", styles["TableCell"]),
        ]]
        for row in review_table_rows[:30]:
            table_data.append([
                Paragraph(str(row.get("reference_number", "")), styles["TableCell"]),
                Paragraph(pdf_text(f"{row.get('title', '')} ({row.get('year', 'n.d.')})"), styles["TableCell"]),
                Paragraph(pdf_text(row.get("methodology", "Not reported")), styles["TableCell"]),
                Paragraph(pdf_text(f"{row.get('datasets', 'Not reported')} / {row.get('algorithms', 'Not reported')}"), styles["TableCell"]),
                Paragraph(pdf_text(f"{row.get('results', 'Not reported')} — Lim: {row.get('limitations', 'Not reported')}"), styles["TableCell"]),
            ])
        tbl = Table(table_data, colWidths=[0.35 * inch, 1.9 * inch, 1.45 * inch, 1.45 * inch, 1.75 * inch], repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f4f9")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d7de")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 10))

    # 5. Research Methodology
    story.append(Paragraph("5. RESEARCH METHODOLOGY", styles["ReportSection"]))
    story.append(Paragraph(
        "This study applies the 12-stage ResearchMate AI workflow: Topic Framing -> Multi-Source Discovery "
        "(OpenAlex, Crossref, Semantic Scholar, and PDF Uploads) -> Metadata Cleaning & DOI Validation -> "
        "Structured Per-Paper Extraction -> Comparative Synthesis -> Descriptive Statistical Analytics -> "
        "Candidate Research Gap Verification.",
        styles["ReportBody"],
    ))

    # 6. Comparative Analysis
    story.append(Paragraph("6. COMPARATIVE ANALYSIS", styles["ReportSection"]))
    comp = analysis.get("comparative_analysis") or {}
    if comp.get("methodology_comparison") and comp["methodology_comparison"] != "Not reported":
        story.append(Paragraph(f"<b>Methodology Comparison:</b> {pdf_text(comp['methodology_comparison'])}", styles["ReportBody"]))
    if comp.get("dataset_comparison") and comp["dataset_comparison"] != "Not reported":
        story.append(Paragraph(f"<b>Dataset Comparison:</b> {pdf_text(comp['dataset_comparison'])}", styles["ReportBody"]))
    if analysis.get("comparison"):
        story.append(Paragraph(pdf_text(analysis["comparison"]), styles["ReportBody"]))

    for provider, comparison in review_sections:
        story.append(Paragraph(f"6.X {pdf_text(provider)} Cross-Check & Outlook", styles["ReportSubsection"]))
        if comparison.get("agreement"):
            story.append(Paragraph(f"<b>Agreement:</b> {pdf_text(comparison['agreement'])}", styles["ReportBody"]))
        if comparison.get("five_year_outlook"):
            story.append(Paragraph(f"<b>Five-year outlook:</b> {pdf_text(comparison['five_year_outlook'])}", styles["ReportBody"]))

    # 7. Research Gaps
    story.append(Paragraph("7. CANDIDATE RESEARCH GAPS", styles["ReportSection"]))
    candidate_gaps = analysis.get("candidate_gaps") or []
    if candidate_gaps:
        for index, item in enumerate(candidate_gaps, start=1):
            if isinstance(item, dict):
                story.append(Paragraph(f"7.{index} {pdf_text(item.get('gap'))}", styles["ReportSubsection"]))
                if item.get("evidence_basis"):
                    story.append(Paragraph(f"<b>Evidence basis:</b> {pdf_text(item['evidence_basis'])}", styles["ReportBody"]))
                if item.get("uncertainty_note"):
                    story.append(Paragraph(f"<b>Uncertainty note:</b> {pdf_text(item['uncertainty_note'])}", styles["ReportBody"]))
    else:
        for index, gap in enumerate(analysis.get("gaps") or [], start=1):
            story.append(Paragraph(f"7.{index} {pdf_text(gap)}", styles["ReportBody"]))

    # 8. Findings & Statistical Analytics
    story.append(Paragraph("8. FINDINGS & STATISTICAL ANALYTICS", styles["ReportSection"]))
    if desc_stats:
        stats_line = (
            f"Total papers: {desc_stats.get('total_papers', len(papers))} | "
            f"Reliable metadata records: {desc_stats.get('reliable_papers', len(papers))} "
            f"({desc_stats.get('completeness_rate', 100)}%) | "
            f"Total citations: {desc_stats.get('total_citations', 0)} | "
            f"Mean citations: {desc_stats.get('mean_citations', 0)} | "
            f"Year span: {desc_stats.get('year_min') or 'N/A'}–{desc_stats.get('year_max') or 'N/A'}."
        )
        story.append(Paragraph(pdf_text(stats_line), styles["ReportBody"]))
    interp = analysis.get("interpretation") or {}
    if interp.get("plain_language_summary"):
        story.append(Paragraph(pdf_text(interp["plain_language_summary"]), styles["ReportBody"]))
    if interp.get("evidence_vs_interpretation_note"):
        story.append(Paragraph(
            f"<b>Evidence vs. Interpretation:</b> {pdf_text(interp['evidence_vs_interpretation_note'])}",
            styles["ReportBody"],
        ))

    # 9. Conclusion & Recommendations
    story.append(Paragraph("9. CONCLUSION & RECOMMENDATIONS", styles["ReportSection"]))
    recs = analysis.get("recommendations") or []
    if recs:
        for rec in recs:
            story.append(Paragraph(f"• {pdf_text(rec)}", styles["ReportBody"]))
    else:
        story.append(Paragraph(
            "Further targeted empirical studies with standardized evaluation metrics and transparent dataset "
            "reporting are recommended to validate the candidate research gaps identified above.",
            styles["ReportBody"],
        ))

    # 10. References (APA 7)
    story.append(Paragraph("10. REFERENCES (APA 7)", styles["ReportSection"]))
    for index, paper in enumerate(papers, start=1):
        if isinstance(paper, dict):
            citation = format_apa7_citation(paper)
            story.append(Paragraph(f"[{index}] {pdf_text(citation)}", styles["ReportBody"]))

    draw_fn = _draw_report_page(report_id)
    document.build(story, onFirstPage=draw_fn, onLaterPages=draw_fn)
    buffer.seek(0)
    return buffer, report_id


def build_docx_report(query, papers, analysis, problem_data=None, analytics_data=None, report_id=None):
    """Build a structured academic DOCX report with APA 7 references."""
    report_id = report_id or f"RM-{uuid.uuid4().hex.upper()}"
    topic_value = str(query or "Research topic not specified").strip()[:250]
    problem = problem_data if isinstance(problem_data, dict) else {}
    analytics = analytics_data if isinstance(analytics_data, dict) else {}
    desc_stats = analytics.get("descriptive_stats") or {}

    doc = DocxDocument()
    title = doc.add_heading("ResearchMate AI — Academic Research Report", level=0)
    for run in title.runs:
        run.font.size = Pt(20)

    doc.add_paragraph(f"Topic: {topic_value}")
    doc.add_paragraph(f"Report ID: {report_id}  |  Selected Works: {len(papers)}")

    doc.add_heading("1. Introduction", level=1)
    doc.add_paragraph(str(analysis.get("overview") or "Not reported"))

    doc.add_heading("2. Research Problem", level=1)
    doc.add_paragraph(f"Domain: {problem.get('domain') or 'Interdisciplinary Academic Research'}")
    doc.add_paragraph(str(problem.get("research_problem") or f"Systematic synthesis on {topic_value}."))

    doc.add_heading("3. Research Objectives & Questions", level=1)
    doc.add_paragraph(f"Primary Objective: {problem.get('primary_objective') or 'Not reported'}")
    for obj in problem.get("secondary_objectives") or []:
        doc.add_paragraph(str(obj), style="List Bullet")
    for rq in problem.get("research_questions") or []:
        doc.add_paragraph(str(rq), style="List Bullet")

    doc.add_heading("4. Literature Review", level=1)
    for idx, cat in enumerate(analysis.get("categories") or [], start=1):
        if isinstance(cat, dict):
            doc.add_heading(f"4.{idx} {cat.get('name', 'Theme')}", level=2)
            if cat.get("focus"):
                doc.add_paragraph(f"Focus: {cat['focus']}")
            if cat.get("synthesis"):
                doc.add_paragraph(str(cat["synthesis"]))

    review_rows = analysis.get("literature_review_table") or []
    if review_rows:
        doc.add_heading("Literature Review Summary Table", level=2)
        table = doc.add_table(rows=1, cols=6)
        table.style = "Table Grid"
        headers = ["#", "Title (Year)", "Objective", "Methodology", "Datasets / Algorithms", "Limitations"]
        for i, h in enumerate(headers):
            table.rows[0].cells[i].text = h
        for row in review_rows:
            cells = table.add_row().cells
            cells[0].text = str(row.get("reference_number", ""))
            cells[1].text = f"{row.get('title', '')} ({row.get('year', 'n.d.')})"
            cells[2].text = str(row.get("objective", "Not reported"))
            cells[3].text = str(row.get("methodology", "Not reported"))
            cells[4].text = f"{row.get('datasets', 'Not reported')} / {row.get('algorithms', 'Not reported')}"
            cells[5].text = str(row.get("limitations", "Not reported"))

    doc.add_heading("5. Comparative Analysis", level=1)
    comp = analysis.get("comparative_analysis") or {}
    doc.add_paragraph(f"Methodology Comparison: {comp.get('methodology_comparison') or analysis.get('comparison') or 'Not reported'}")
    doc.add_paragraph(f"Dataset Comparison: {comp.get('dataset_comparison') or 'Not reported'}")

    doc.add_heading("6. Candidate Research Gaps", level=1)
    for item in analysis.get("candidate_gaps") or []:
        if isinstance(item, dict):
            doc.add_paragraph(f"- {item.get('gap', '')} (Basis: {item.get('evidence_basis', 'Not reported')})")

    doc.add_heading("7. Statistical Analytics & Interpretation", level=1)
    if desc_stats:
        doc.add_paragraph(
            f"Corpus: {desc_stats.get('total_papers', len(papers))} works | "
            f"Citations Total: {desc_stats.get('total_citations', 0)} | "
            f"Mean Citations: {desc_stats.get('mean_citations', 0)} | "
            f"Year Span: {desc_stats.get('year_min') or 'N/A'}–{desc_stats.get('year_max') or 'N/A'}"
        )
    interp = analysis.get("interpretation") or {}
    if interp.get("plain_language_summary"):
        doc.add_paragraph(str(interp["plain_language_summary"]))

    doc.add_heading("8. Recommendations & Conclusion", level=1)
    for rec in analysis.get("recommendations") or ["Conduct empirical validation on standardized benchmarks."]:
        doc.add_paragraph(str(rec), style="List Bullet")

    doc.add_heading("9. References (APA 7)", level=1)
    for idx, paper in enumerate(papers, start=1):
        if isinstance(paper, dict):
            doc.add_paragraph(f"[{idx}] {format_apa7_citation(paper)}")

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer, report_id


def build_csv_export(papers, analysis=None):
    """Export cleaned literature metadata and per-paper structured analysis as CSV."""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Reference #", "Title", "Authors", "Year", "Journal / Venue", "Source API",
        "Citations", "DOI / URL", "Objective", "Methodology", "Algorithms",
        "Datasets", "Results", "Limitations", "APA 7 Citation",
    ])

    analyses_by_title = {}
    if isinstance(analysis, dict) and isinstance(analysis.get("paper_analyses"), list):
        for item in analysis["paper_analyses"]:
            if isinstance(item, dict) and item.get("title"):
                analyses_by_title[item["title"].strip().lower()] = item

    for idx, paper in enumerate(papers or [], start=1):
        if not isinstance(paper, dict):
            continue
        item = analyses_by_title.get((paper.get("title") or "").strip().lower(), {})
        writer.writerow([
            idx,
            paper.get("title") or "Untitled work",
            "; ".join(paper.get("authors") or []),
            paper.get("year") if paper.get("year") is not None else "Not reported",
            paper.get("journal") or "Not reported",
            paper.get("source_api") or "OpenAlex",
            paper.get("cited_by_count", 0),
            paper.get("doi") or paper.get("url") or "Not reported",
            item.get("objectives", "Not reported"),
            item.get("methodology", "Not reported"),
            "; ".join(item.get("algorithms", ["Not reported"])) if isinstance(item.get("algorithms"), list) else "Not reported",
            "; ".join(item.get("datasets", ["Not reported"])) if isinstance(item.get("datasets"), list) else "Not reported",
            item.get("results", "Not reported"),
            item.get("limitations", "Not reported"),
            format_apa7_citation(paper),
        ])

    data = BytesIO(output.getvalue().encode("utf-8-sig"))
    data.seek(0)
    return data


def _create_report_styles():
    styles = getSampleStyleSheet()
    styles["Title"].alignment = TA_LEFT
    styles["Title"].fontName = "Helvetica-Bold"
    styles["Title"].fontSize = 20
    styles["Title"].leading = 25
    styles["Title"].textColor = colors.HexColor("#1f1f1f")
    styles["Title"].spaceAfter = 6

    styles["BodyText"].alignment = TA_LEFT
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 14.5
    styles["BodyText"].textColor = colors.HexColor("#3c4043")
    styles["BodyText"].spaceAfter = 6

    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        alignment=TA_JUSTIFY,
        fontSize=10,
        leading=14.5,
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="ReportSection",
        parent=styles["Heading1"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1a73e8"),
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True,
    ))
    styles.add(ParagraphStyle(
        name="ReportSubsection",
        parent=styles["Heading2"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1f1f1f"),
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True,
    ))
    return styles


def build_section_pdf(section, query, data, report_id=None):
    """Build a properly aligned PDF for any individual ResearchMate AI section."""
    report_id = report_id or f"RM-{uuid.uuid4().hex.upper()}"
    section_key = str(section or "section").strip().lower()
    topic_value = str(query or "ResearchMate AI Output").strip()[:250]
    payload = data if isinstance(data, dict) else {}

    section_titles = {
        "dashboard": "Dashboard & AI Chat Transcript",
        "topic": "1. Research Problem & Objectives",
        "discovery": "2. Paper Discovery & Data Cleaning",
        "pdf": "3. PDF Upload & Extracted Sections",
        "literature": "4. Literature Review & APA 7 References",
        "comparative": "5. Comparative Analysis & Patterns",
        "gaps": "6. Research Interpretation & Candidate Gaps",
        "analytics": "7. Research Analytics & Statistics",
    }
    heading_title = section_titles.get(section_key, "ResearchMate AI Section Output")

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        title=f"{heading_title}: {topic_value}",
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
    )
    styles = _create_report_styles()
    story = [
        Paragraph(f"RESEARCHMATE AI — {pdf_text(heading_title.upper())}", styles["Title"]),
        Paragraph(f"<b>Topic / Context:</b> {pdf_text(topic_value)}", styles["BodyText"]),
        Paragraph(f"<b>Report ID:</b> {report_id}", styles["BodyText"]),
        Spacer(1, 10),
    ]

    if section_key == "dashboard":
        messages = payload.get("messages") or []
        story.append(Paragraph("AI CHAT TRANSCRIPT", styles["ReportSection"]))
        if not messages:
            story.append(Paragraph("No chat messages recorded in this session yet.", styles["ReportBody"]))
        for msg in messages:
            if isinstance(msg, dict):
                role = "You" if msg.get("role") == "user" else "ResearchMate AI"
                story.append(Paragraph(f"<b>{role}:</b> {pdf_text(msg.get('content'))}", styles["ReportBody"]))

    elif section_key == "topic":
        prob = payload.get("problem") or payload
        story.append(Paragraph("RESEARCH PROBLEM & DOMAIN", styles["ReportSection"]))
        story.append(Paragraph(f"<b>Academic Domain:</b> {pdf_text(prob.get('domain') or 'Not reported')}", styles["ReportBody"]))
        story.append(Paragraph(pdf_text(prob.get("research_problem") or "Not reported"), styles["ReportBody"]))
        if prob.get("keywords"):
            story.append(Paragraph(f"<b>Keywords:</b> {pdf_text(', '.join(str(k) for k in prob['keywords']))}", styles["ReportBody"]))
        if prob.get("scope"):
            story.append(Paragraph(f"<b>Scope:</b> {pdf_text(prob['scope'])}", styles["ReportBody"]))
        if prob.get("boundaries"):
            story.append(Paragraph("BOUNDARIES", styles["ReportSubsection"]))
            for b in prob["boundaries"]:
                story.append(Paragraph(f"• {pdf_text(b)}", styles["ReportBody"]))
        story.append(Paragraph("RESEARCH OBJECTIVES & QUESTIONS", styles["ReportSection"]))
        story.append(Paragraph(f"<b>Primary Objective:</b> {pdf_text(prob.get('primary_objective') or 'Not reported')}", styles["ReportBody"]))
        for obj in prob.get("secondary_objectives") or []:
            story.append(Paragraph(f"• {pdf_text(obj)}", styles["ReportBody"]))
        if prob.get("research_questions"):
            story.append(Paragraph("TARGET RESEARCH QUESTIONS", styles["ReportSubsection"]))
            for rq in prob["research_questions"]:
                story.append(Paragraph(f"• {pdf_text(rq)}", styles["ReportBody"]))

    elif section_key == "discovery":
        papers = payload.get("papers") or []
        summary = payload.get("cleaning_summary") or {}
        if summary:
            story.append(Paragraph("DATA CLEANING SUMMARY", styles["ReportSection"]))
            story.append(Paragraph(
                f"Raw records: {summary.get('raw_count', len(papers))} | "
                f"Unique cleaned: {summary.get('cleaned_count', len(papers))} | "
                f"Duplicates removed: {summary.get('duplicates_removed', 0)} | "
                f"Reliable metadata: {summary.get('reliable_count', len(papers))}",
                styles["ReportBody"],
            ))
        story.append(Paragraph(f"COLLECTED PAPERS ({len(papers)})", styles["ReportSection"]))
        for idx, p in enumerate(papers[:60], start=1):
            if isinstance(p, dict):
                authors = ", ".join(p.get("authors") or []) or "Author not reported"
                story.append(Paragraph(f"[{idx}] <b>{pdf_text(p.get('title'))}</b>", styles["ReportBody"]))
                story.append(Paragraph(
                    pdf_text(f"{authors} ({p.get('year') or 'n.d.'}) · {p.get('journal') or 'Venue not reported'} · Source: {p.get('source_api') or 'OpenAlex'}"),
                    styles["BodyText"],
                ))
                if p.get("doi") or p.get("url"):
                    story.append(Paragraph(pdf_text(p.get("doi") or p.get("url")), styles["BodyText"]))

    elif section_key == "pdf":
        docs = payload.get("pdfs") or []
        story.append(Paragraph(f"UPLOADED PDF DOCUMENTS ({len(docs)})", styles["ReportSection"]))
        if not docs:
            story.append(Paragraph("No uploaded PDF documents in this session.", styles["ReportBody"]))
        for doc in docs:
            if isinstance(doc, dict):
                story.append(Paragraph(pdf_text(doc.get("title") or doc.get("filename")), styles["ReportSubsection"]))
                story.append(Paragraph(
                    f"<b>File:</b> {pdf_text(doc.get('filename'))} | <b>Pages:</b> {doc.get('page_count', '?')} | <b>DOI:</b> {pdf_text(doc.get('doi') or 'Not reported')}",
                    styles["BodyText"],
                ))
                for sec_name, sec_text in (doc.get("sections") or {}).items():
                    story.append(Paragraph(f"<b>{pdf_text(sec_name.upper())}:</b> {pdf_text(str(sec_text)[:1500])}", styles["ReportBody"]))

    elif section_key == "literature":
        analysis = payload.get("analysis") or {}
        story.append(Paragraph("THEMATIC CLUSTERS", styles["ReportSection"]))
        for idx, cat in enumerate(analysis.get("categories") or [], start=1):
            if isinstance(cat, dict):
                story.append(Paragraph(f"{idx}. {pdf_text(cat.get('name'))}", styles["ReportSubsection"]))
                if cat.get("focus"):
                    story.append(Paragraph(f"<b>Focus:</b> {pdf_text(cat['focus'])}", styles["ReportBody"]))
                if cat.get("synthesis"):
                    story.append(Paragraph(pdf_text(cat["synthesis"]), styles["ReportBody"]))
        story.append(Paragraph("STRUCTURED LITERATURE REVIEW TABLE", styles["ReportSection"]))
        for row in analysis.get("literature_review_table") or []:
            story.append(Paragraph(
                f"[{row.get('reference_number', '')}] <b>{pdf_text(row.get('title'))} ({pdf_text(row.get('year'))})</b> — "
                f"Methodology: {pdf_text(row.get('methodology'))}; Datasets: {pdf_text(row.get('datasets'))}; "
                f"Limitations: {pdf_text(row.get('limitations'))}",
                styles["ReportBody"],
            ))
        story.append(Paragraph("APA 7 REFERENCES", styles["ReportSection"]))
        for idx, ref in enumerate(analysis.get("apa7_references") or [], start=1):
            story.append(Paragraph(f"[{idx}] {pdf_text(ref)}", styles["ReportBody"]))

    elif section_key == "comparative":
        analysis = payload.get("analysis") or {}
        comp = analysis.get("comparative_analysis") or {}
        pat = analysis.get("patterns") or {}
        story.append(Paragraph("RESEARCH OVERVIEW", styles["ReportSection"]))
        story.append(Paragraph(pdf_text(analysis.get("overview") or "Not reported"), styles["ReportBody"]))
        story.append(Paragraph("METHODOLOGY & DATASET COMPARISON", styles["ReportSection"]))
        story.append(Paragraph(f"<b>Methodologies:</b> {pdf_text(comp.get('methodology_comparison') or 'Not reported')}", styles["ReportBody"]))
        story.append(Paragraph(f"<b>Datasets:</b> {pdf_text(comp.get('dataset_comparison') or 'Not reported')}", styles["ReportBody"]))
        if analysis.get("comparison"):
            story.append(Paragraph(pdf_text(analysis["comparison"]), styles["ReportBody"]))
        story.append(Paragraph("PATTERN IDENTIFICATION", styles["ReportSection"]))
        story.append(Paragraph(f"<b>Frequent Methods:</b> {pdf_text(', '.join(pat.get('frequent_methods') or []) or 'Not reported')}", styles["ReportBody"]))
        story.append(Paragraph(f"<b>Popular Algorithms:</b> {pdf_text(', '.join(pat.get('popular_algorithms') or []) or 'Not reported')}", styles["ReportBody"]))
        story.append(Paragraph(f"<b>Publication Trends:</b> {pdf_text(pat.get('publication_trends') or 'Not reported')}", styles["ReportBody"]))

    elif section_key == "gaps":
        analysis = payload.get("analysis") or {}
        interp = analysis.get("interpretation") or {}
        story.append(Paragraph("RESEARCH INTERPRETATION", styles["ReportSection"]))
        story.append(Paragraph(pdf_text(interp.get("plain_language_summary") or analysis.get("overview") or "Not reported"), styles["ReportBody"]))
        story.append(Paragraph("CANDIDATE RESEARCH GAPS", styles["ReportSection"]))
        for idx, gap in enumerate(analysis.get("candidate_gaps") or [], start=1):
            if isinstance(gap, dict):
                story.append(Paragraph(f"{idx}. {pdf_text(gap.get('gap'))}", styles["ReportSubsection"]))
                story.append(Paragraph(f"<b>Evidence basis:</b> {pdf_text(gap.get('evidence_basis') or 'Not reported')}", styles["ReportBody"]))
                story.append(Paragraph(f"<b>Uncertainty note:</b> {pdf_text(gap.get('uncertainty_note') or 'Requires verification.')}", styles["ReportBody"]))
        if analysis.get("recommendations"):
            story.append(Paragraph("FUTURE RESEARCH DIRECTIONS", styles["ReportSection"]))
            for rec in analysis["recommendations"]:
                story.append(Paragraph(f"• {pdf_text(rec)}", styles["ReportBody"]))

    elif section_key == "analytics":
        analytics = payload.get("analytics") or {}
        stats = analytics.get("descriptive_stats") or {}
        story.append(Paragraph("DESCRIPTIVE STATISTICS", styles["ReportSection"]))
        story.append(Paragraph(
            f"Total Papers: {stats.get('total_papers', 0)} | "
            f"Reliable Metadata: {stats.get('reliable_papers', 0)} ({stats.get('completeness_rate', 0)}%) | "
            f"Total Citations: {stats.get('total_citations', 0)} | "
            f"Mean / Median Citations: {stats.get('mean_citations', 0)} / {stats.get('median_citations', 0)} | "
            f"Year Span: {stats.get('year_min') or 'N/A'}–{stats.get('year_max') or 'N/A'}",
            styles["ReportBody"],
        ))
        for label, key in (
            ("PUBLICATION YEAR DISTRIBUTION", "year_distribution"),
            ("METHODOLOGY DISTRIBUTION", "methodology_distribution"),
            ("RESEARCH DOMAIN / VENUE DISTRIBUTION", "domain_distribution"),
            ("ALGORITHM FREQUENCY", "algorithm_distribution"),
        ):
            items = analytics.get(key) or []
            if items:
                story.append(Paragraph(label, styles["ReportSection"]))
                for item in items:
                    story.append(Paragraph(f"• {pdf_text(item.get('label'))}: {item.get('count', 0)}", styles["ReportBody"]))

    draw_fn = _draw_report_page(report_id)
    document.build(story, onFirstPage=draw_fn, onLaterPages=draw_fn)
    buffer.seek(0)
    return buffer, report_id
