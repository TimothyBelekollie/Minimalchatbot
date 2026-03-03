import asyncio
import json
import logging
import random
import time
from typing import Any, Dict, List, Optional

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.chat import LLMOutput

logger = logging.getLogger("llm")

class LLMClient:
    """
    Service-layer wrapper around the LLM provider.
    Includes:
      - async HTTP calls
      - timeouts
      - retries with exponential backoff + jitter
      - concurrency limiting (semaphore)
      - structured output validation (Pydantic)
    """

    def __init__(self) -> None:
        self._sem = asyncio.Semaphore(settings.max_concurrency)

    async def generate(self, messages: List[Dict[str, str]], request_id: str) -> LLMOutput:
        if settings.llm_mode.upper() == "MOCK":
            return self._mock(messages)

        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is missing but llm_mode=OPENAI")

        async with self._sem:
            return await self._openai_chat(messages, request_id=request_id)

    def _mock(self, messages: List[Dict[str, str]]) -> LLMOutput:
        # A deterministic “LLM-like” response for interviews where external tools aren’t allowed.
        user_text = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_text = m.get("content", "")
                break

        reply = (
            "MOCK MODE: I received your message. "
            f"You said: {user_text[:200]}"
        )
        return LLMOutput(reply=reply, action="NONE", confidence=0.75)

    async def _openai_chat(self, messages: List[Dict[str, str]], request_id: str) -> LLMOutput:
        url = f"{settings.openai_base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }

        # Force JSON-only behavior (works even if not perfect; we still validate)
        system_contract = (
            "Return ONLY valid JSON with keys: reply (string), action (NONE|HANDOFF|CREATE_TICKET), "
            "confidence (0..1). No extra text."
        )

        # Prepend system contract
        patched_messages = [{"role": "system", "content": system_contract}] + messages

        payload = {
            "model": settings.openai_model,
            "messages": patched_messages,
            "temperature": 0.2,
        }

        t0 = time.time()
        async with httpx.AsyncClient(timeout=settings.request_timeout_s) as client:
            resp = await self._post_with_backoff(client, url, headers, payload, request_id=request_id)
            data = resp.json()
            raw = data["choices"][0]["message"]["content"]

        dt = time.time() - t0
        logger.info(f"llm_call_ok request_id={request_id} latency_s={dt:.3f}")

        # Validate structured output
        return self._validate_llm_output(raw, request_id=request_id)

    async def _post_with_backoff(
        self,
        client: httpx.AsyncClient,
        url: str,
        headers: Dict[str, str],
        payload: Dict[str, Any],
        request_id: str,
    ) -> httpx.Response:
        for attempt in range(settings.max_retries):
            resp = await client.post(url, json=payload, headers=headers)

            # success
            if resp.status_code < 400 and resp.status_code != 429:
                return resp

            # rate limit
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                if retry_after:
                    delay = float(retry_after)
                else:
                    delay = settings.base_delay_s * (2 ** attempt) + random.uniform(0, 0.2)
                logger.warning(f"rate_limited request_id={request_id} attempt={attempt+1} sleep_s={delay:.2f}")
                await asyncio.sleep(delay)
                continue

            # transient server errors
            if resp.status_code in (500, 502, 503, 504):
                delay = settings.base_delay_s * (2 ** attempt) + random.uniform(0, 0.2)
                logger.warning(f"server_error request_id={request_id} status={resp.status_code} attempt={attempt+1} sleep_s={delay:.2f}")
                await asyncio.sleep(delay)
                continue

            # other errors: raise
            resp.raise_for_status()

        raise RuntimeError(f"LLM call failed after retries request_id={request_id}")

    def _validate_llm_output(self, raw: str, request_id: str) -> LLMOutput:
        # Step 1: JSON parse
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            # Safe fallback (do not crash / do not act)
            logger.error(f"invalid_json request_id={request_id}")
            return LLMOutput(reply="Sorry — I couldn’t format a valid response. Please try again.", action="NONE", confidence=0.0)

        # Step 2: Schema validation (Pydantic)
        try:
            return LLMOutput(**parsed)
        except ValidationError as e:
            logger.error(f"schema_validation_failed request_id={request_id} err={str(e)[:300]}")
            return LLMOutput(reply="Sorry — I produced an invalid response structure. Please try again.", action="NONE", confidence=0.0)