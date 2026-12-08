import unittest
from unittest.mock import Mock, patch

import requests

from backend.services import chat_service, pdf_service
from backend.services.ollama_service import (
    OllamaServiceError,
    OllamaUnavailableError,
    generate_completion,
)


class OllamaServiceTests(unittest.TestCase):
    @patch("backend.services.ollama_service.requests.post")
    def test_completion_uses_local_model_and_returns_text(self, post):
        response = Mock()
        response.json.return_value = {"response": "A local answer."}
        post.return_value = response

        answer = generate_completion("Prompt", {"temperature": 0.2})

        self.assertEqual(answer, "A local answer.")
        post.assert_called_once()
        self.assertEqual(
            post.call_args.kwargs["json"]["model"],
            "llama3.2:3b",
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["prompt"],
            "Prompt",
        )

    @patch(
        "backend.services.ollama_service.requests.post",
        side_effect=requests.exceptions.ConnectionError("offline"),
    )
    def test_connection_errors_are_explicit(self, _post):
        with self.assertRaises(OllamaUnavailableError):
            generate_completion("Prompt", {})

    @patch("backend.services.ollama_service.requests.post")
    def test_empty_model_response_is_an_error(self, post):
        response = Mock()
        response.json.return_value = {"response": ""}
        post.return_value = response

        with self.assertRaises(OllamaServiceError):
            generate_completion("Prompt", {})


class ChatServiceTests(unittest.TestCase):
    @patch("backend.services.chat_service.generate_completion")
    def test_domain_and_recent_history_are_added_to_prompt(self, generate):
        generate.return_value = "Study answer."

        answer = chat_service.generate_response(
            "Education",
            "Explain this.",
            history=[
                {"role": "user", "content": "Earlier question"},
                {"role": "assistant", "content": "Earlier answer"},
            ],
        )

        self.assertEqual(answer, "Study answer.")
        prompt = generate.call_args.args[0]
        self.assertIn("CURRENT DOMAIN:\nEducation", prompt)
        self.assertIn("Earlier question", prompt)
        self.assertIn("Explain this.", prompt)

    def test_unsupported_domain_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            chat_service.generate_response("Unknown", "Question")


class PdfServiceTests(unittest.TestCase):
    @patch("backend.services.pdf_service.generate_completion")
    def test_summary_uses_backend_completion(self, generate):
        generate.return_value = "Document summary."

        result = pdf_service.generate_pdf_summary(
            [{"page": 1, "text": "A document about astronomy."}],
            summary_type="summary",
        )

        self.assertEqual(result, "Document summary.")
        self.assertIn("astronomy", generate.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
