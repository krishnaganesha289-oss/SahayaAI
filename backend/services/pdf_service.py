from utils import pdf_engine
from backend.services.ollama_service import generate_completion


def extract_pdf_pages(pdf_bytes):
    return pdf_engine.extract_pdf_pages(pdf_bytes)


def get_relevant_pages(pages, question, max_pages=4):
    context, source_pages = pdf_engine.find_relevant_pages(
        pages,
        question,
        max_pages=max_pages,
    )
    selected_pages = [
        {
            "page": page["page"],
            "text": page.get("text", "").strip()[:3500],
        }
        for page in pages
        if page["page"] in source_pages
    ]
    return context, source_pages, selected_pages


def generate_pdf_answer(question, document_context, history=None):
    prompt = pdf_engine.build_pdf_answer_prompt(
        question,
        document_context,
        history=history,
    )
    return generate_completion(
        prompt,
        {
            "temperature": 0.2,
            "num_predict": 400,
            "num_ctx": 4096,
        },
    )


def generate_pdf_summary(pages, summary_type="summary"):
    prompt = pdf_engine.build_pdf_summary_prompt(
        pages,
        summary_type=summary_type,
    )
    return generate_completion(
        prompt,
        {
            "temperature": 0.2,
            "num_predict": 500,
            "num_ctx": 4096,
        },
    )
