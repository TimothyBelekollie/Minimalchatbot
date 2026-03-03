import pytest
from pydantic import ValidationError
from app.schemas.chat import LLMOutput

def test_llm_output_valid():
    out = LLMOutput(reply="hello", action="NONE", confidence=0.9)
    assert out.confidence == 0.9

def test_llm_output_invalid_confidence():
    with pytest.raises(ValidationError):
        LLMOutput(reply="hi", action="NONE", confidence=1.5)