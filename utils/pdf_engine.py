import re
import math
import pymupdf as fitz


# ============================================================
# OLLAMA CONFIGURATION
# ============================================================

OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:3b"

MAX_PDF_SIZE_MB = 20
MAX_PDF_SIZE_BYTES = MAX_PDF_SIZE_MB * 1024 * 1024
MAX_PDF_PAGES = 500
MAX_EXTRACTED_TEXT_CHARS = 1_000_000


# ============================================================
# STOP WORDS
# ============================================================

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been",
    "being", "but", "by", "can", "could", "did", "do",
    "does", "for", "from", "had", "has", "have", "he",
    "her", "here", "hers", "him", "his", "how", "i",
    "if", "in", "into", "is", "it", "its", "may", "me",
    "might", "more", "most", "my", "no", "not", "of",
    "on", "or", "our", "ours", "she", "should", "so",
    "some", "such", "than", "that", "the", "their",
    "theirs", "them", "then", "there", "these", "they",
    "this", "those", "through", "to", "too", "up", "us",
    "was", "we", "were", "what", "when", "where", "which",
    "who", "why", "will", "with", "would", "you", "your",
    "yours", "please", "tell", "explain", "describe",
    "give", "show", "document", "pdf", "according",
}


# ============================================================
# EXTRACT TEXT FROM PDF
# ============================================================

def extract_pdf_pages(pdf_bytes):
    """
    Extract readable text from a PDF.

    Returns:
        A list of dictionaries:
        [
            {"page": 1, "text": "..."},
            {"page": 2, "text": "..."}
        ]

    Page numbers start at 1.
    """

    if not pdf_bytes:
        raise ValueError("The uploaded PDF is empty.")

    if len(pdf_bytes) > MAX_PDF_SIZE_BYTES:
        raise ValueError(
            "The PDF is too large. "
            f"The maximum supported size is "
            f"{MAX_PDF_SIZE_MB} MB."
        )

    pages = []
    extracted_text_chars = 0

    try:
        with fitz.open(
            stream=pdf_bytes,
            filetype="pdf",
        ) as document:

            if document.is_encrypted:
                raise ValueError(
                    "This PDF is encrypted or password-protected."
                )

            page_count = len(document)

            if page_count == 0:
                raise ValueError("This PDF contains no pages.")

            if page_count > MAX_PDF_PAGES:
                raise ValueError(
                    "The PDF has too many pages. "
                    f"The maximum supported count is {MAX_PDF_PAGES}."
                )

            for index, page in enumerate(document):

                text = page.get_text("text").strip()

                if text:
                    extracted_text_chars += len(text)

                    if extracted_text_chars > MAX_EXTRACTED_TEXT_CHARS:
                        raise ValueError(
                            "The PDF contains too much text to process. "
                            f"The maximum supported amount is "
                            f"{MAX_EXTRACTED_TEXT_CHARS:,} characters."
                        )

                    pages.append(
                        {
                            "page": index + 1,
                            "text": text,
                        }
                    )

    except ValueError:
        raise

    except Exception as error:
        raise ValueError(
            f"Could not read the PDF: {error}"
        ) from error

    if not pages:
        raise ValueError(
            "No readable text was found. "
            "This may be a scanned PDF that needs OCR."
        )

    return pages


# ============================================================
# TOKENIZE TEXT
# ============================================================

def tokenize(text):
    """
    Convert text into useful lowercase search terms.
    """

    words = re.findall(
        r"[a-zA-Z0-9]+",
        text.lower(),
    )

    return [
        word
        for word in words
        if len(word) > 2 and word not in STOP_WORDS
    ]


# ============================================================
# FIND RELEVANT PDF PAGES
# ============================================================

def find_relevant_pages(
    pages,
    question,
    max_pages=4,
):
    """
    Find pages that are likely to be relevant to a question.

    Uses standard Python only; no scikit-learn required.

    Returns:
        context: Text from selected pages.
        source_pages: List of original PDF page numbers.
    """

    if max_pages < 0:
        raise ValueError("max_pages must be non-negative.")

    if not pages:
        return "", []

    query_terms = tokenize(question)

    if not query_terms:
        selected_pages = pages[:min(2, max_pages)]

        context = "\n\n".join(
            (
                f"[PDF page {item['page']}]\n"
                f"{item['text'][:3500]}"
            )
            for item in selected_pages
        )

        return context, [
            item["page"] for item in selected_pages
        ]

    query_set = set(query_terms)

    tokenized_pages = []

    document_frequency = {}

    for page in pages:

        words = tokenize(page.get("text", ""))

        tokenized_pages.append(
            {
                "page": page,
                "words": words,
                "counts": {},
            }
        )

        unique_words = set(words)

        for word in unique_words:
            document_frequency[word] = (
                document_frequency.get(word, 0) + 1
            )

    total_pages = max(len(pages), 1)

    ranked_pages = []

    for item in tokenized_pages:

        counts = {}

        for word in item["words"]:
            counts[word] = counts.get(word, 0) + 1

        item["counts"] = counts

        score = 0.0

        for term in query_set:

            frequency = counts.get(term, 0)

            if frequency == 0:
                continue

            df = document_frequency.get(term, 0)

            # Rare terms receive a higher weight.
            inverse_frequency = math.log(
                1 + total_pages / (1 + df)
            )

            score += (
                (1 + math.log(frequency))
                * inverse_frequency
            )

        if score > 0:
            ranked_pages.append(
                (
                    score,
                    item["page"]["page"],
                )
            )

    if not ranked_pages:
        # Fall back to the beginning of the document.
        selected_pages = pages[:min(2, max_pages)]

    else:
        ranked_pages.sort(
            key=lambda item: item[0],
            reverse=True,
        )

        selected_numbers = [
            page_number
            for _, page_number in ranked_pages[:max_pages]
        ]

        selected_set = set(selected_numbers)

        # Preserve original PDF page order.
        selected_pages = [
            page
            for page in pages
            if page["page"] in selected_set
        ]

    context_parts = []

    for page in selected_pages:

        page_text = page.get("text", "").strip()

        if not page_text:
            continue

        context_parts.append(
            f"[PDF page {page['page']}]\n"
            f"{page_text[:3500]}"
        )

    context = "\n\n".join(context_parts)

    source_pages = [
        page["page"]
        for page in selected_pages
    ]

    return context, source_pages


# ============================================================
# GENERATE PDF QUESTION-ANSWERING RESPONSE
# ============================================================

def build_pdf_answer_prompt(
    question,
    document_context,
    history=None,
):
    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    if not document_context or not document_context.strip():
        raise ValueError("No readable document text was retrieved.")

    history = history or []

    conversation_parts = []

    for message in history[-6:]:

        role = message.get("role", "")

        if role not in ("user", "assistant"):
            continue

        content = str(
            message.get("content", "")
        ).strip()

        if not content:
            continue

        label = "User" if role == "user" else "Assistant"

        conversation_parts.append(
            f"{label}: {content[:1500]}"
        )

    conversation = "\n".join(conversation_parts)

    return f"""
You are Sahaya AI's PDF research assistant.

Answer the user's question using the supplied PDF excerpts.

CONVERSATION HISTORY:
{conversation if conversation else "No previous messages."}

PDF EXCERPTS:
{document_context[:12000]}

CURRENT QUESTION:
{question.strip()}

INSTRUCTIONS:
1. Answer directly and clearly.
2. Use only information supported by the supplied excerpts.
3. Do not invent facts or claim you read pages not supplied.
4. If the answer is not available in the excerpts, say so.
5. Cite relevant PDF page numbers when possible.
6. Understand follow-up questions using the conversation history.
7. If the question asks for a summary of the entire document,
   clarify that your answer is based on the retrieved excerpts.

ANSWER:
"""


def generate_pdf_answer(question, document_context, history=None):
    from backend.services.ollama_service import generate_completion

    return generate_completion(
        build_pdf_answer_prompt(question, document_context, history),
        {
            "temperature": 0.2,
            "num_predict": 400,
            "num_ctx": 4096,
        },
    )


# ============================================================
# GENERATE PDF SUMMARY OR KEY POINTS
# ============================================================

def build_pdf_summary_prompt(
    pages,
    summary_type="summary",
):
    if not pages:
        raise ValueError("No readable PDF content is available.")

    # Limit the prompt size for a small local model.
    max_chars = 12000

    document_parts = []
    total_chars = 0

    for page in pages:

        page_text = page.get("text", "").strip()

        if not page_text:
            continue

        remaining = max_chars - total_chars

        if remaining <= 0:
            break

        page_text = page_text[:remaining]

        document_parts.append(
            f"[PDF page {page.get('page', '?')}]\n"
            f"{page_text}"
        )

        total_chars += len(page_text)

    document_text = "\n\n".join(document_parts)

    if not document_text.strip():
        raise ValueError("No readable text was found in the PDF.")

    if summary_type not in ("summary", "key_points"):
        raise ValueError("summary_type must be 'summary' or 'key_points'.")

    if summary_type == "key_points":

        instruction = """
Extract the most important points from the supplied document.

Present them as a numbered list.
Keep each point clear and informative.
Include important facts, concepts, dates and figures
when they are present in the supplied text.
Do not invent additional facts.
"""

    else:

        instruction = """
Write a clear, well-organized summary of the supplied document.

Explain its main purpose, central ideas and conclusions.
Use headings and simple language where appropriate.
Preserve important facts and figures accurately.
Do not invent additional facts.
"""

    return f"""
You are Sahaya AI, a document understanding assistant.

TASK:
{instruction}

RULES:
- Use only the supplied document text.
- Do not invent missing information.
- The supplied text may represent only part of a long document.
- Do not claim to have processed text that was not supplied.

DOCUMENT EXCERPTS:
{document_text}

YOUR RESPONSE:
"""


def generate_pdf_summary(pages, summary_type="summary"):
    from backend.services.ollama_service import generate_completion

    return generate_completion(
        build_pdf_summary_prompt(pages, summary_type),
        {
            "temperature": 0.2,
            "num_predict": 500,
            "num_ctx": 4096,
        },
    )