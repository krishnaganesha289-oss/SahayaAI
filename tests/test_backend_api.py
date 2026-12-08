import asyncio
import unittest
from unittest.mock import patch

import httpx
import pymupdf as fitz

from backend.main import app
from backend.services.document_store import document_store


class TestClient:
    def request(self, method, url, **kwargs):
        async def send():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
            ) as client:
                return await client.request(method, url, **kwargs)

        return asyncio.run(send())

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self.request("POST", url, **kwargs)

    def delete(self, url, **kwargs):
        return self.request("DELETE", url, **kwargs)


client = TestClient()


def create_pdf():
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "A short document about astronomy.")
    content = document.tobytes()
    document.close()
    return content


class HealthAndDomainApiTests(unittest.TestCase):
    @patch("backend.api.routes.check_ollama_connection")
    def test_health_reports_backend_and_ollama_status(self, check_connection):
        check_connection.return_value = (True, "Model ready.")

        response = client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ollama_available"])
        self.assertEqual(response.json()["ollama_message"], "Model ready.")

    def test_domains_lists_all_assistants(self):
        response = client.get("/api/domains")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["name"] for item in response.json()],
            [
                "Education",
                "Health Information",
                "Travel & Places",
                "Career",
                "General Knowledge",
                "Emergency Information",
            ],
        )


class ChatApiTests(unittest.TestCase):
    @patch("backend.api.routes.chat_service.generate_response")
    def test_chat_validates_payload_and_returns_answer(self, generate):
        generate.return_value = "A clear answer."

        response = client.post(
            "/api/chat",
            json={
                "domain": "Education",
                "question": "Explain gravity.",
                "history": [{"role": "user", "content": "What is mass?"}],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"answer": "A clear answer."})
        generate.assert_called_once()

    def test_chat_rejects_an_unsupported_domain(self):
        response = client.post(
            "/api/chat",
            json={"domain": "Unsupported", "question": "Hello"},
        )

        self.assertEqual(response.status_code, 422)


class DocumentApiTests(unittest.TestCase):
    def setUp(self):
        self.pdf_bytes = create_pdf()
        response = client.post(
            "/api/documents",
            content=self.pdf_bytes,
            headers={
                "Content-Type": "application/pdf",
                "X-File-Name": "astronomy.pdf",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        self.document = response.json()

    def tearDown(self):
        document_store.delete(self.document["document_id"])

    def test_upload_returns_metadata_without_extracted_pages(self):
        self.assertEqual(self.document["file_name"], "astronomy.pdf")
        self.assertEqual(self.document["page_count"], 1)
        self.assertNotIn("pages", self.document)

    @patch("backend.api.routes.pdf_service.generate_pdf_summary")
    def test_summary_uses_backend_document(self, generate):
        generate.return_value = "Astronomy summary."

        response = client.post(
            f"/api/documents/{self.document['document_id']}/summary",
            json={"summary_type": "summary"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"summary": "Astronomy summary."})
        generate.assert_called_once()

    @patch("backend.api.routes.pdf_service.generate_pdf_answer")
    def test_question_returns_answer_and_source_text(self, generate):
        generate.return_value = "The document discusses astronomy."

        response = client.post(
            f"/api/documents/{self.document['document_id']}/questions",
            json={"question": "What is this document about?"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["answer"], "The document discusses astronomy.")
        self.assertEqual(data["source_pages"], [1])
        self.assertIn("astronomy", data["sources"][0]["text"].lower())

    def test_invalid_pdf_is_rejected(self):
        response = client.post(
            "/api/documents",
            content=b"not a pdf",
            headers={
                "Content-Type": "application/pdf",
                "X-File-Name": "broken.pdf",
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_delete_is_idempotent_and_removes_document(self):
        document_id = self.document["document_id"]

        response = client.delete(f"/api/documents/{document_id}")
        second_response = client.delete(f"/api/documents/{document_id}")

        self.assertEqual(response.status_code, 204)
        self.assertEqual(second_response.status_code, 204)
        with self.assertRaises(LookupError):
            document_store.get(document_id)

    def test_expired_or_missing_document_returns_not_found(self):
        response = client.post(
            "/api/documents/not-a-document/summary",
            json={"summary_type": "summary"},
        )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
