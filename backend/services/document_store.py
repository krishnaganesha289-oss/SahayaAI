import threading
import time
import uuid

from backend.services.pdf_service import extract_pdf_pages


MAX_STORED_DOCUMENTS = 8
DOCUMENT_TTL_SECONDS = 30 * 60


class DocumentNotFoundError(LookupError):
    """Raised when a document is missing or its temporary lease expired."""


class DocumentStoreFullError(RuntimeError):
    """Raised when the process-local document store has reached its limit."""


class DocumentStore:
    def __init__(self):
        self._documents = {}
        self._lock = threading.RLock()

    def _remove_expired(self, now):
        expired_ids = [
            document_id
            for document_id, document in self._documents.items()
            if now - document["created_at"] >= DOCUMENT_TTL_SECONDS
        ]
        for document_id in expired_ids:
            del self._documents[document_id]

    def create(self, file_name, pdf_bytes):
        pages = extract_pdf_pages(pdf_bytes)
        now = time.monotonic()
        with self._lock:
            self._remove_expired(now)
            if len(self._documents) >= MAX_STORED_DOCUMENTS:
                raise DocumentStoreFullError(
                    "The temporary document limit has been reached. "
                    "Clear an existing document and try again."
                )

            document_id = uuid.uuid4().hex
            document = {
                "document_id": document_id,
                "file_name": file_name[:255],
                "page_count": len(pages),
                "pages": pages,
                "created_at": now,
            }
            self._documents[document_id] = document
            return self.metadata(document)

    def get(self, document_id):
        now = time.monotonic()
        with self._lock:
            self._remove_expired(now)
            document = self._documents.get(document_id)
            if document is None:
                raise DocumentNotFoundError(
                    "Document not found or its temporary storage expired."
                )
            return document

    def delete(self, document_id):
        now = time.monotonic()
        with self._lock:
            self._remove_expired(now)
            return self._documents.pop(document_id, None) is not None

    @staticmethod
    def metadata(document):
        return {
            "document_id": document["document_id"],
            "file_name": document["file_name"],
            "page_count": document["page_count"],
        }


document_store = DocumentStore()
