"""
Generator — handles Claude API calls, JSON parsing, retries, and error handling.
Thread-safe: multiple calls to generate_table_data may overlap when the
Orchestrator runs tables in parallel within a phase.
"""
from __future__ import annotations

import json
import random
import threading
import time

import anthropic

from .prompts.system import SYSTEM_PROMPT

MAX_RETRIES = 3
BASE_DELAY_S = 2.0


def _backoff_delay(attempt: int) -> float:
    """Exponential backoff with jitter (seconds)."""
    base = BASE_DELAY_S * (2 ** attempt)
    return base + random.random() * base * 0.3


def _parse_json_response(text: str) -> list[dict]:
    """
    Parse JSON from Claude's response text.

    Handles common LLM quirks: markdown fences, leading text, etc.
    """
    cleaned = text.strip()

    # Strip markdown code fences
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
        cleaned = cleaned.rstrip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].rstrip()

    first = cleaned.find("[")
    last = cleaned.rfind("]")

    if first == -1 or last == -1 or last <= first:
        raise ValueError("Response does not contain a JSON array")

    parsed = json.loads(cleaned[first : last + 1])

    if not isinstance(parsed, list):
        raise ValueError("Parsed JSON is not an array")

    return parsed


class Generator:
    """Anthropic SDK wrapper — thread-safe for concurrent table generation."""

    def __init__(self, config: dict) -> None:
        self.client = anthropic.Anthropic(api_key=config["api_key"])
        self.model = config["model"]
        self.verbose = config.get("verbose", False)

        # Usage counters — protected by a lock for thread-safe updates.
        self._lock = threading.Lock()
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_api_calls = 0

    def generate_table_data(self, table_name: str, prompt: str) -> list[dict]:
        """
        Generate data for a single table by calling the Claude API.

        Thread-safe: may be called concurrently from multiple threads.
        Retries on rate limits, transient errors, and malformed JSON.
        """
        last_error: Exception | None = None

        for attempt in range(MAX_RETRIES):
            try:
                if attempt > 0:
                    delay = _backoff_delay(attempt - 1)
                    if self.verbose:
                        print(
                            f"  ↻ Retry {attempt}/{MAX_RETRIES} for {table_name} "
                            f"(waiting {delay:.0f}s)"
                        )
                    time.sleep(delay)

                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=8192,
                    system=SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": prompt}],
                )

                with self._lock:
                    self.total_api_calls += 1
                    if response.usage:
                        self.total_input_tokens += response.usage.input_tokens or 0
                        self.total_output_tokens += response.usage.output_tokens or 0

                text = "".join(
                    block.text for block in response.content if block.type == "text"
                )

                if not text.strip():
                    raise ValueError("Empty response from Claude API")

                rows = _parse_json_response(text)

                if self.verbose:
                    print(f"  ✓ {table_name}: {len(rows)} rows generated")

                return rows

            except anthropic.RateLimitError as e:
                last_error = e
                if self.verbose:
                    print(f"  ⚠ Rate limited on {table_name}")

            except (ValueError, json.JSONDecodeError) as e:
                last_error = e
                if attempt == 0:
                    if self.verbose:
                        print(f"  ⚠ Malformed JSON from {table_name}, retrying with fixup prompt")
                    prompt += (
                        "\n\nIMPORTANT: Your previous response was not valid JSON. "
                        "Respond with ONLY a valid JSON array. No text before or after."
                    )
                else:
                    raise

            except (anthropic.APIConnectionError, anthropic.APITimeoutError) as e:
                last_error = e

        raise RuntimeError(
            f"Failed to generate {table_name} after {MAX_RETRIES} attempts: {last_error}"
        )

    def get_usage_summary(self) -> dict:
        with self._lock:
            return {
                "input_tokens": self.total_input_tokens,
                "output_tokens": self.total_output_tokens,
                "api_calls": self.total_api_calls,
            }
