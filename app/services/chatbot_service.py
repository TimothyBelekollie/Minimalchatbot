import logging
from typing import Dict, List

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.llm_client import LLMClient
from app.utils.safety import redact_basic_pii, contains_pii

logger = logging.getLogger("chatbot")

class ChatbotService:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        # minimal in-memory session store for demo/interview
        self.sessions: Dict[str, List[dict]] = {}

    async def chat(self, req: ChatRequest, request_id: str) -> ChatResponse:
        msg = req.message.strip()
        if contains_pii(msg):
            msg = redact_basic_pii(msg)

        history = self.sessions.get(req.session_id, [])
        history.append({"role": "user", "content": msg})

        # Keep last N messages (avoid unbounded growth)
        history = history[-10:]
        self.sessions[req.session_id] = history

        out = await self.llm.generate(history, request_id=request_id)

        # Allow-list actions (enterprise safety)
        allowed_actions = {"NONE", "HANDOFF", "CREATE_TICKET"}
        action = out.action if out.action in allowed_actions else "NONE"

        # Append assistant reply to history
        history.append({"role": "assistant", "content": out.reply})
        self.sessions[req.session_id] = history[-10:]

        logger.info(f"chat_ok request_id={request_id} session_id={req.session_id} action={action} conf={out.confidence:.2f}")

        return ChatResponse(
            session_id=req.session_id,
            reply=out.reply,
            action=action,
            confidence=out.confidence,
        )