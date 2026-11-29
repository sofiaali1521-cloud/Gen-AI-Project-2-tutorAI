"""Gemini API wrapper for StudyForge AI using the official google-genai SDK."""

from __future__ import annotations

import json
import os
from typing import Any, Iterator

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from studyforge.settings import SUPPORTED_MODELS


class LLMServiceError(Exception):
    """User-friendly error raised when Gemini API requests fail."""

    def __init__(
        self,
        message: str,
        *,
        category: str = "unknown",
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.category = category
        self.status_code = status_code


def normalize_api_error(exc: Exception, model: str) -> LLMServiceError:
    """Map SDK and network exceptions to clear, actionable messages."""
    if isinstance(exc, LLMServiceError):
        return exc

    detail = str(exc)[:350]
    lower = detail.lower()

    if isinstance(exc, ValueError) and "api key" in lower:
        return LLMServiceError(
            "Gemini API key is missing. Set `GEMINI_API_KEY` in your `.env` file.",
            category="missing_key",
        )

    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in (401, 403) or "api_key_invalid" in lower or "permission" in lower:
            return LLMServiceError(
                "Invalid or unauthorized Gemini API key. Verify `GEMINI_API_KEY` in `.env`.",
                category="auth",
                status_code=code,
            )
        if code == 429 or "quota" in lower or "rate" in lower:
            return LLMServiceError(
                f"Rate limit or quota reached for `{model}`. Try again shortly or switch models.",
                category="quota",
                status_code=429,
            )
        if code == 404 or "not found" in lower:
            return LLMServiceError(
                f"Model `{model}` was not found. Choose another model in the sidebar.",
                category="not_found",
                status_code=404,
            )
        if code and code >= 500:
            return LLMServiceError(
                f"Gemini service is temporarily busy (HTTP {code}). Please retry in a moment.",
                category="server",
                status_code=code,
            )
        return LLMServiceError(
            f"Gemini API error: {detail}",
            category="api_error",
            status_code=code,
        )

    if isinstance(exc, (TimeoutError, ConnectionError)):
        return LLMServiceError(
            "Network timeout or connection issue while contacting Gemini.",
            category="network",
        )

    return LLMServiceError(f"Unexpected AI error: {detail}", category="unknown")


class GeminiEngine:
    """Stateless-friendly Gemini client supporting streaming and structured JSON output."""

    def __init__(self, api_key: str = "", model: str = SUPPORTED_MODELS[0]) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        self.model = model or SUPPORTED_MODELS[0]
        self._client: genai.Client | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key != "your_gemini_api_key_here")

    def _get_client(self) -> genai.Client:
        if not self.is_configured:
            raise LLMServiceError(
                "Gemini API key is not configured. Add `GEMINI_API_KEY` to `.env` or enter it in the sidebar.",
                category="missing_key",
            )
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def set_credentials(self, api_key: str, model: str | None = None) -> None:
        """Update API key or model at runtime and reset cached client."""
        cleaned = api_key.strip()
        if cleaned != self.api_key:
            self.api_key = cleaned
            self._client = None
        if model:
            self.model = model.strip()

    @staticmethod
    def _build_contents(
        history: list[dict[str, str]],
        user_prompt: str,
    ) -> list[types.Content]:
        contents: list[types.Content] = []
        for turn in history:
            role = "model" if turn.get("role") == "assistant" else "user"
            text = (turn.get("content") or "").strip()
            if text:
                contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)]))
        return contents

    def stream_chat(
        self,
        *,
        system_instruction: str,
        history: list[dict[str, str]],
        user_prompt: str,
        temperature: float = 0.5,
    ) -> Iterator[str]:
        """Stream response text chunks for a tutoring turn."""
        client = self._get_client()
        contents = self._build_contents(history, user_prompt)
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
        )
        try:
            for chunk in client.models.generate_content_stream(
                model=self.model,
                contents=contents,
                config=config,
            ):
                if getattr(chunk, "text", None):
                    yield chunk.text
        except Exception as exc:
            raise normalize_api_error(exc, self.model) from exc

    def generate_text(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> str:
        """Generate a single non-streaming text response."""
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
        )
        try:
            resp = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=config,
            )
            return (getattr(resp, "text", None) or "").strip()
        except Exception as exc:
            raise normalize_api_error(exc, self.model) from exc

    def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        schema: type[BaseModel],
        temperature: float = 0.3,
    ) -> Any:
        """Generate and validate a Pydantic-structured JSON response."""
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=schema,
        )
        try:
            resp = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=config,
            )
            raw_text = (getattr(resp, "text", None) or "").strip()
            if getattr(resp, "parsed", None) is not None:
                return resp.parsed
            data = json.loads(raw_text)
            return schema.model_validate(data)
        except Exception as exc:
            raise normalize_api_error(exc, self.model) from exc
