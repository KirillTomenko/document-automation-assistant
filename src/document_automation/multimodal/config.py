"""Bounded local-only configuration. Loading settings performs no I/O."""

import os
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MultimodalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["ollama", "mock"] = "ollama"
    allow_paid: Literal[False] = False
    model: Literal["qwen2.5:1.5b"] = "qwen2.5:1.5b"
    fallback_model: Literal["gemma3:1b"] = "gemma3:1b"
    ollama_url: Literal["http://127.0.0.1:11434"] = "http://127.0.0.1:11434"
    num_ctx: int = Field(default=2048, ge=512, le=2048)
    temperature: Literal[0] = 0
    ocr_languages: Literal["eng+rus", "eng", "rus"] = "eng+rus"
    ocr_timeout: int = Field(default=30, ge=1, le=30)
    max_file_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=10 * 1024 * 1024)
    max_pdf_pages: int = Field(default=5, ge=1, le=5)
    max_concurrency: Literal[1] = 1
    ai_analysis: Literal[False] = False
    ai_reporting: Literal[False] = False
    tesseract_executable: str = Field(default="tesseract", min_length=1)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None):
        source = os.environ if env is None else env
        values = {}
        for name in cls.model_fields:
            key = "MDP_" + name.upper()
            if key not in source:
                continue
            value = source[key]
            if name in {"allow_paid", "ai_analysis", "ai_reporting"}:
                if value.lower() not in {"true", "false"}:
                    raise ValueError(f"{key} must be true or false")
                values[name] = value.lower() == "true"
            elif name in {"temperature", "max_concurrency"}:
                values[name] = int(value)
            else:
                values[name] = value
        return cls.model_validate(values)
