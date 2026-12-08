from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


AssistantDomain = Literal[
    "Education",
    "Health Information",
    "Travel & Places",
    "Career",
    "General Knowledge",
    "Emergency Information",
]


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: AssistantDomain
    question: str = Field(min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=40)


class ChatResponse(BaseModel):
    answer: str


class DomainInfo(BaseModel):
    name: AssistantDomain
    description: str


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    ollama_available: bool
    ollama_message: str
    model: str


class DocumentResponse(BaseModel):
    document_id: str
    file_name: str
    page_count: int


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary_type: Literal["summary", "key_points"] = "summary"


class SummaryResponse(BaseModel):
    summary: str


class DocumentQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=40)


class DocumentSource(BaseModel):
    page: int
    text: str


class DocumentQuestionResponse(BaseModel):
    answer: str
    source_pages: list[int]
    sources: list[DocumentSource]
