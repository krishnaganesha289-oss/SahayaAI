import unittest
from unittest.mock import patch

import pymupdf as fitz

from utils import pdf_engine


def create_pdf(page_texts):
    document = fitz.open()

    for text in page_texts:
        page = document.new_page()
        page.insert_text((72, 72), text)

    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


class ExtractPdfPagesTests(unittest.TestCase):
    def test_extracts_text_with_one_based_page_numbers(self):
        pages = pdf_engine.extract_pdf_pages(
            create_pdf(["First page", "Second page"])
        )

        self.assertEqual(
            pages,
            [
                {"page": 1, "text": "First page"},
                {"page": 2, "text": "Second page"},
            ],
        )

    def test_rejects_files_over_the_size_limit(self):
        with patch.object(pdf_engine, "MAX_PDF_SIZE_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "too large"):
                pdf_engine.extract_pdf_pages(b"xx")

    def test_rejects_documents_over_the_page_limit(self):
        with patch.object(pdf_engine, "MAX_PDF_PAGES", 1):
            with self.assertRaisesRegex(ValueError, "too many pages"):
                pdf_engine.extract_pdf_pages(
                    create_pdf(["First page", "Second page"])
                )

    def test_rejects_documents_over_the_extracted_text_limit(self):
        with patch.object(
            pdf_engine,
            "MAX_EXTRACTED_TEXT_CHARS",
            4,
        ):
            with self.assertRaisesRegex(ValueError, "too much text"):
                pdf_engine.extract_pdf_pages(
                    create_pdf(["Long text"])
                )


class FindRelevantPagesTests(unittest.TestCase):
    def test_rejects_negative_page_limit(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            pdf_engine.find_relevant_pages([], "question", max_pages=-1)

    def test_returns_matching_page_in_document_order(self):
        pages = [
            {"page": 1, "text": "A general introduction"},
            {"page": 2, "text": "Important evidence about astronomy"},
            {"page": 3, "text": "A second astronomy reference"},
        ]

        context, source_pages = pdf_engine.find_relevant_pages(
            pages,
            "astronomy",
            max_pages=1,
        )

        self.assertEqual(source_pages, [2])
        self.assertIn("[PDF page 2]", context)


if __name__ == "__main__":
    unittest.main()
