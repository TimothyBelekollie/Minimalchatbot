from pydantic import BaseModel, Field
from typing import Literal

class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)

class ChatResponse(BaseModel):
    session_id: str
    reply: str
    # optional “assistant action” pattern (enterprise automation vibe)
    action: Literal["NONE", "HANDOFF", "CREATE_TICKET"] = "NONE"
    confidence: float = Field(ge=0.0, le=1.0)

class LLMOutput(BaseModel):
    reply: str = Field(min_length=1, max_length=4000)
    action: Literal["NONE", "HANDOFF", "CREATE_TICKET"] = "NONE"
    confidence: float = Field(ge=0.0, le=1.0)