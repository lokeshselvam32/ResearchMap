from io import BytesIO
import os
import tempfile
import unittest
from unittest.mock import patch

from reportlab.pdfgen import canvas

import app
from researchmate.analysis_patterns import enrich_analysis_result, format_apa7_citation
from researchmate.analytics import compute_research_analytics
from researchmate.collection_cleaning import clean_and_deduplicate_papers, is_valid_doi


def _make_sample_pdf_bytes(text_lines):
    buf = BytesIO()
    c = canvas.Canvas(buf)
    y = 760
    for line in text_lines:
        c.drawString(72, y, line)
        y -= 18
    c.save()
    buf.seek(0)
    return buf.read()


class ResearchMateTests(unittest.TestCase):
    def setUp(self):
        app.app.config.update(TESTING=True)
        self.client = app.app.test_client()
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.temp_db.close()
        self.db_patch = patch.object(app, "DB_PATH", self.temp_db.name)
        self.db_patch.start()
        app.init_db()
        self.addCleanup(self._cleanup_db)

    def _cleanup_db(self):
        self.db_patch.stop()
        if os.path.exists(self.temp_db.name):
            os.remove(self.temp_db.name)

    def test_skills_endpoint_returns_12_skills_and_quality_rules(self):
        response = self.client.get("/api/skills")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(len(payload["skills"]), 12)
        self.assertGreaterEqual(len(payload["quality_rules"]), 8)

    def test_problem_endpoint_works_with_baseline_fallback(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "", "GROQ_API_KEY": "", "OPENROUTER_API_KEY": ""}):
            response = self.client.post("/api/problem", json={"topic": "Federated learning in healthcare"})
        self.assertEqual(response.status_code, 200)
        problem = response.get_json()["problem"]
        self.assertEqual(problem["topic"], "Federated learning in healthcare")
        self.assertTrue(problem["keywords"])
        self.assertEqual(len(problem["research_questions"]), 4)
        self.assertIn("primary_objective", problem)

    def test_cleaning_deduplicates_by_doi_and_title_and_validates_dois(self):
        self.assertTrue(is_valid_doi("10.1038/s41586-020-2649-2"))
        self.assertTrue(is_valid_doi("https://doi.org/10.1000/xyz123"))
        self.assertFalse(is_valid_doi("invalid-doi"))

        raw = [
            {"title": "Study A", "year": 2023, "authors": ["Jane Doe"], "doi": "10.1000/abc", "abstract": "Alpha"},
            {"title": "Study A duplicate", "year": 2023, "authors": ["Jane Doe"], "doi": "https://doi.org/10.1000/abc"},
            {"title": "Study B", "year": "2024", "authors": [], "doi": None, "abstract": ""},
        ]
        cleaned, summary = clean_and_deduplicate_papers(raw)
        self.assertEqual(summary["raw_count"], 3)
        self.assertEqual(summary["cleaned_count"], 2)
        self.assertEqual(summary["duplicates_removed"], 1)
        self.assertIn("authors", cleaned[1]["missing_fields"])
        self.assertIn("doi", cleaned[1]["missing_fields"])

    def test_collect_endpoint_aggregates_and_cleans_sources(self):
        class FakeResp:
            def __init__(self, data):
                self._data = data

            def raise_for_status(self):
                pass

            def json(self):
                return self._data

        oa_data = {"results": [{"id": "https://openalex.org/W1", "title": "Paper One", "publication_year": 2022, "doi": "https://doi.org/10.1000/1", "authorships": [{"author": {"display_name": "A. Author"}}]}]}
        cr_data = {"message": {"items": [{"DOI": "10.1000/1", "title": ["Paper One"], "issued": {"date-parts": [[2022]]}}]}}
        s2_data = {"data": [{"paperId": "S2-1", "title": "Paper Two", "year": 2024, "authors": [{"name": "B. Author"}], "externalIds": {"DOI": "10.1000/2"}, "citationCount": 15}]}

        with patch.object(app.requests, "get", side_effect=[FakeResp(oa_data), FakeResp(cr_data), FakeResp(s2_data)]):
            response = self.client.get("/api/collect?q=deep+learning&sources=openalex,crossref,semanticscholar")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["cleaning_summary"]["cleaned_count"], 2)
        self.assertEqual(payload["cleaning_summary"]["duplicates_removed"], 1)
        self.assertEqual(payload["analytics"]["descriptive_stats"]["total_papers"], 2)

    def test_upload_pdf_extracts_sections_and_metadata(self):
        pdf_bytes = _make_sample_pdf_bytes([
            "A Study on Machine Learning",
            "Abstract",
            "This paper investigates neural networks on medical datasets. DOI: 10.1234/ml.2024",
            "Methodology",
            "We evaluated Random Forest and CNN models.",
            "Limitations",
            "Small cohort size in rural clinics.",
        ])
        response = self.client.post(
            "/api/upload-pdf",
            data={"file": (BytesIO(pdf_bytes), "sample_study.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200)
        paper = response.get_json()["paper"]
        self.assertEqual(paper["source_api"], "PDF Upload")
        self.assertIn("methodology", paper["sections"])
        self.assertEqual(paper["doi"], "https://doi.org/10.1234/ml.2024")

    def test_analytics_and_enrichment_mark_missing_fields_as_not_reported(self):
        papers = [
            {"reference_number": 1, "title": "CNN Diagnostics", "year": 2023, "authors": ["Alice Smith"], "cited_by_count": 20, "doi": "https://doi.org/10.1000/cnn"},
            {"reference_number": 2, "title": "Survey on AI", "year": 2024, "authors": ["Bob Jones"], "cited_by_count": 10},
        ]
        enriched = enrich_analysis_result({"overview": "Test overview", "gaps": ["Limited benchmark size"]}, papers)
        self.assertEqual(enriched["paper_analyses"][0]["methodology"], "Not reported")
        self.assertEqual(enriched["literature_review_table"][0]["datasets"], "Not reported")
        self.assertIn("Smith, A. (2023)", format_apa7_citation(papers[0]))

        stats = compute_research_analytics(papers)
        self.assertEqual(stats["descriptive_stats"]["total_citations"], 30)
        self.assertEqual(stats["descriptive_stats"]["mean_citations"], 15.0)
        self.assertIn("publication_trend_line", stats["charts"])

    def test_docx_and_csv_exports(self):
        payload = {
            "query": "AI Diagnostics",
            "papers": [{"title": "Medical CNN", "authors": ["Alice Smith"], "year": 2024, "doi": "https://doi.org/10.1000/cnn"}],
            "analysis": enrich_analysis_result({"overview": "Solid empirical results."}, [{"title": "Medical CNN"}]),
        }
        docx_res = self.client.post("/api/report/docx", json=payload)
        self.assertEqual(docx_res.status_code, 200)
        self.assertEqual(docx_res.mimetype, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertTrue(docx_res.data.startswith(b"PK"))

        csv_res = self.client.post("/api/report/csv", json=payload)
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("Medical CNN", csv_res.get_data(as_text=True))

    def test_optional_auth_and_history_workflow(self):
        guest_hist = self.client.get("/api/history")
        self.assertEqual(guest_hist.status_code, 401)

        reg = self.client.post("/api/auth/register", json={"username": "researcher1", "password": "secret123"})
        self.assertEqual(reg.status_code, 201)

        save = self.client.post("/api/history", json={"title": "Test Session", "kind": "chat", "payload": {"messages": []}})
        self.assertEqual(save.status_code, 201)

        listed = self.client.get("/api/history")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()["items"]), 1)

    def test_section_pdf_exports_for_all_sections(self):
        for sec in ("dashboard", "topic", "discovery", "pdf", "literature", "comparative", "gaps", "analytics"):
            res = self.client.post("/api/report/section", json={
                "section": sec,
                "query": "AI Research",
                "data": {"messages": [{"role": "user", "content": "Hello"}]},
            })
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.mimetype, "application/pdf")
            self.assertTrue(res.data.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
