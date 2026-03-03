
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Use a real key if allowed; otherwise use MOCK mode for the test.
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4.1-mini"

    # Reliability / performance
    request_timeout_s: float = 20.0
    max_retries: int = 6
    base_delay_s: float = 0.5
    max_concurrency: int = 5

    # Run without external LLMs (good for interviews)
    llm_mode: str = "MOCK"  # "MOCK" or "OPENAI"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()