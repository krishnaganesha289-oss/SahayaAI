"""Compatibility exports for the backend-owned AI services."""

from backend.services.chat_service import (
    DOMAIN_INSTRUCTIONS,
    generate_response,
)
from backend.services.ollama_service import (
    OLLAMA_MODEL,
    OLLAMA_URL,
    check_ollama_connection,
)

__all__ = [
    "DOMAIN_INSTRUCTIONS",
    "OLLAMA_MODEL",
    "OLLAMA_URL",
    "check_ollama_connection",
    "generate_response",
]
