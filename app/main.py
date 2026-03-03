import uuid
import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.logging import setup_logging
from app.schemas.chat import ChatRequest
from app.services.llm_client import LLMClient
from app.services.chatbot_service import ChatbotService

setup_logging()
logger = logging.getLogger("api")

app = FastAPI(title="FastAPI Chatbot (Enterprise Pattern)")

llm = LLMClient()
chatbot = ChatbotService(llm)

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/chat")
async def chat(req: ChatRequest, request: Request):
    request_id = request.state.request_id
    try:
        res = await chatbot.chat(req, request_id=request_id)
        return res.model_dump()
    except Exception as e:
        logger.exception(f"chat_failed request_id={request_id}")
        return JSONResponse(status_code=500, content={"error": str(e), "request_id": request_id})