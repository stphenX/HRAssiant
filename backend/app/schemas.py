from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChunkDetail(BaseModel):
    id: int
    position: int
    section: str
    text: str


class CandidateSummary(BaseModel):
    id: int
    name: str
    target_role: str
    skills: list[str]
    resume_id: int
    file_type: str


class CandidateDetail(CandidateSummary):
    email: str
    phone: str
    education_summary: str
    work_summary: str
    project_summary: str
    raw_text: str
    original_filename: str
    chunks: list[ChunkDetail]


class Citation(BaseModel):
    candidate_id: int
    candidate_name: str
    resume_id: int
    filename: str
    chunk_id: int
    section: str
    text: str
    position: int


class ChatRequest(BaseModel):
    conversation_id: str
    message: str = Field(min_length=1, max_length=4000)

    @field_validator('message')
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError('消息不能为空')
        return value.strip()


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    conversation_id: str


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    citations: list[Citation] = []


class ConversationResponse(BaseModel):
    id: str
    messages: list[MessageResponse]


class HealthResponse(BaseModel):
    status: str
    model_configured: bool
    resume_count: int
