# FastAPI Chatbot (Enterprise Pattern)

Features:
- Service layer (LLMClient)
- Async + timeouts
- Retries w/ exponential backoff + jitter
- Concurrency limiting (semaphore)
- Structured output validation (Pydantic)
- Basic PII redaction + allow-listed actions
- Request-ID logging

## Run
python -3.12 -m venv .venv
# Windows:
.\.venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# keep LLM_MODE=MOCK for offline interview

uvicorn app.main:app --reload

## Test
pytest -q

## Example request
POST /chat
{
  "session_id": "demo1",
  "message": "Hello!"
}