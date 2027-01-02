import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import openai

from app.core.config import get_settings

SYSTEM = ("You are Executive, a personal assistant. Be concise and accurate. "
          "You cannot use tools or take actions yet, so never claim that you did.")


@dataclass
class ModelResult:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    complete: bool = True


class ProviderError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code, self.message, self.retryable = code, message, retryable


class ModelProvider(Protocol):
    def generate(self, messages: list[dict],
                 on_delta: Callable[[str], None]) -> ModelResult: ...


class FakeProvider:
    def generate(self, messages, on_delta):
        text = "You said: " + messages[-1]["content"]
        on_delta(text)
        return ModelResult(text, input_tokens=5, output_tokens=7)


class OpenAIProvider:
    def __init__(self):
        self.settings = get_settings()
        if not self.settings.openai_api_key:
            raise ProviderError("MODEL_NOT_CONFIGURED", "The model is not configured")
        self.client = openai.OpenAI(
            api_key=self.settings.openai_api_key, timeout=60, max_retries=0)

    def generate(self, messages, on_delta):
        parts, final = [], None
        try:
            stream = self.client.responses.create(
                model=self.settings.openai_model, instructions=SYSTEM,
                input=messages, reasoning={"effort": "low"},
                max_output_tokens=self.settings.max_output_tokens,
                store=False, stream=True)
            for event in stream:
                if event.type in ("response.output_text.delta", "response.refusal.delta"):
                    parts.append(event.delta)
                    on_delta(event.delta)
                elif event.type in ("response.completed", "response.incomplete"):
                    final = event.response
                elif event.type in ("response.failed", "error"):
                    raise ProviderError("MODEL_ERROR", "The model could not reply")
        except openai.RateLimitError as exc:
            code = str(exc.code)
            if any(word in code for word in ("spend_limit", "quota", "credit")):
                raise ProviderError("MODEL_BUDGET_EXCEEDED",
                                    "The model spending limit has been reached")
            raise ProviderError("MODEL_RATE_LIMITED", "The model is busy", True)
        except (openai.APIConnectionError, openai.InternalServerError):
            raise ProviderError("MODEL_UNAVAILABLE", "The model is unavailable", True)
        except openai.APIError as exc:
            logging.getLogger(__name__).error("OpenAI error: %s", exc)
            if any(word in str(exc).lower() for word in ("credit", "quota", "spend limit")):
                raise ProviderError("MODEL_BUDGET_EXCEEDED",
                                    "The model has no credits or budget left")
            raise ProviderError("MODEL_ERROR", "The model request failed")
        if final is None:
            raise ProviderError("MODEL_ERROR", "The model reply ended early")
        return ModelResult("".join(parts), final.usage.input_tokens,
                           final.usage.output_tokens, final.status == "completed")


def get_model_provider() -> ModelProvider:
    if get_settings().model_provider == "fake":
        return FakeProvider()
    return OpenAIProvider()