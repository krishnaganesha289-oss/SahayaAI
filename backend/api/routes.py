from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from starlette.concurrency import run_in_threadpool
from urllib.parse import unquote

from backend.schemas import (
    ChatRequest,
    ChatResponse,
    DocumentQuestionRequest,
    DocumentQuestionResponse,
    DocumentResponse,
    DomainInfo,
    HealthResponse,
    SummaryRequest,
    SummaryResponse,
)
from backend.services import chat_service, pdf_service
from backend.services.document_store import (
    DocumentNotFoundError,
    DocumentStoreFullError,
    document_store,
)
from backend.services.ollama_service import (
    OLLAMA_MODEL,
    OllamaServiceError,
    OllamaUnavailableError,
    check_ollama_connection,
)
from utils.pdf_engine import MAX_PDF_SIZE_BYTES


router = APIRouter(prefix="/api")


def _raise_ollama_http_error(error):
    if isinstance(error, OllamaUnavailableError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=str(error),
    ) from error


@router.get("/health", response_model=HealthResponse)
def health():
    available, message = check_ollama_connection()
    return {
        "status": "ok",
        "ollama_available": available,
        "ollama_message": message,
        "model": OLLAMA_MODEL,
    }


@router.get("/domains", response_model=list[DomainInfo])
def domains():
    return chat_service.list_domains()


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    try:
        answer = chat_service.generate_response(
            payload.domain,
            payload.question,
            history=[
                message.model_dump()
                for message in payload.history
            ],
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error
    except OllamaServiceError as error:
        _raise_ollama_http_error(error)
    return {"answer": answer}


@router.post(
    "/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/pdf": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                }
            },
        }
    },
)
async def upload_document(
    request: Request,
    file_name: Annotated[
        str,
        Header(alias="X-File-Name", min_length=1, max_length=255),
    ],
):
    if request.headers.get("content-type", "").split(";")[0].strip() != (
        "application/pdf"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload must use the application/pdf content type.",
        )
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_PDF_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="The PDF exceeds the 20 MB upload limit.",
        )

    pdf_buffer = bytearray()
    async for chunk in request.stream():
        pdf_buffer.extend(chunk)
        if len(pdf_buffer) > MAX_PDF_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="The PDF exceeds the 20 MB upload limit.",
            )

    try:
        return await run_in_threadpool(
            document_store.create,
            unquote(file_name),
            bytes(pdf_buffer),
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error
    except DocumentStoreFullError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error


def _get_document(document_id):
    try:
        return document_store.get(document_id)
    except DocumentNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


@router.post(
    "/documents/{document_id}/summary",
    response_model=SummaryResponse,
)
def summarize_document(document_id: str, payload: SummaryRequest):
    document = _get_document(document_id)
    try:
        summary = pdf_service.generate_pdf_summary(
            document["pages"],
            summary_type=payload.summary_type,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error
    except OllamaServiceError as error:
        _raise_ollama_http_error(error)
    return {"summary": summary}


@router.post(
    "/documents/{document_id}/questions",
    response_model=DocumentQuestionResponse,
)
def ask_document(document_id: str, payload: DocumentQuestionRequest):
    document = _get_document(document_id)
    try:
        context, source_pages, sources = pdf_service.get_relevant_pages(
            document["pages"],
            payload.question,
        )
        answer = pdf_service.generate_pdf_answer(
            payload.question,
            context,
            history=[
                message.model_dump()
                for message in payload.history
            ],
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except OllamaServiceError as error:
        _raise_ollama_http_error(error)
    return {
        "answer": answer,
        "source_pages": source_pages,
        "sources": sources,
    }


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(document_id: str):
    document_store.delete(document_id)
