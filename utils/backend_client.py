import os
from urllib.parse import quote

import requests


API_BASE_URL = os.environ.get(
    "SAHAYA_API_URL",
    "http://127.0.0.1:8000",
).rstrip("/")
MAX_PDF_SIZE_MB = 20


class BackendError(RuntimeError):
    """Raised when the Sahaya API request fails."""


def _request(method, path, *, timeout=10, **kwargs):
    url = f"{API_BASE_URL}{path}"
    try:
        response = requests.request(
            method,
            url,
            timeout=timeout,
            **kwargs,
        )
    except requests.exceptions.Timeout as error:
        raise BackendError(
            "The Sahaya backend took too long to respond."
        ) from error
    except requests.exceptions.ConnectionError as error:
        raise BackendError(
            "Cannot connect to the Sahaya backend. Start it with "
            "`python -m uvicorn backend.main:app --host 127.0.0.1 "
            "--port 8000`."
        ) from error
    except requests.exceptions.RequestException as error:
        raise BackendError(
            f"Could not contact the Sahaya backend: {error}"
        ) from error

    if not response.ok:
        try:
            data = response.json()
            detail = data.get("detail", response.text)
        except ValueError:
            detail = response.text
        if not detail:
            detail = f"HTTP {response.status_code}"
        raise BackendError(str(detail))

    if response.status_code == 204:
        return None

    try:
        return response.json()
    except ValueError as error:
        raise BackendError(
            "The Sahaya backend returned an invalid response."
        ) from error


def get_health():
    return _request("GET", "/api/health", timeout=5)


def get_domains():
    return _request("GET", "/api/domains")


def chat(domain, question, history=None):
    return _request(
        "POST",
        "/api/chat",
        json={
            "domain": domain,
            "question": question,
            "history": history or [],
        },
        timeout=(5, 310),
    )


def upload_document(file_name, pdf_bytes):
    return _request(
        "POST",
        "/api/documents",
        data=pdf_bytes,
        headers={
            "Content-Type": "application/pdf",
            "X-File-Name": quote(file_name, safe=""),
        },
        timeout=(5, 60),
    )


def summarize_document(document_id, summary_type):
    return _request(
        "POST",
        f"/api/documents/{document_id}/summary",
        json={"summary_type": summary_type},
        timeout=(5, 310),
    )


def ask_document(document_id, question, history=None):
    return _request(
        "POST",
        f"/api/documents/{document_id}/questions",
        json={
            "question": question,
            "history": history or [],
        },
        timeout=(5, 310),
    )


def delete_document(document_id):
    return _request(
        "DELETE",
        f"/api/documents/{document_id}",
        timeout=10,
    )
