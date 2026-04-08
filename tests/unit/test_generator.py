"""
Unit tests for generator internals (generator.py).

Tests focus on _parse_json_response and _backoff_delay, which are
pure functions. Generator.generate_table_data integration is covered
in the orchestrator integration tests.
"""
import json
import math

import pytest

from clarity_synth.generator import _backoff_delay, _parse_json_response


# ── _parse_json_response ──────────────────────────────────────────────────────

class TestParseJsonResponse:
    def test_plain_json_array(self):
        text = '[{"PAT_ID": "Z1"}, {"PAT_ID": "Z2"}]'
        result = _parse_json_response(text)
        assert len(result) == 2
        assert result[0]["PAT_ID"] == "Z1"

    def test_strips_leading_whitespace(self):
        text = '   \n[{"PAT_ID": "Z1"}]'
        result = _parse_json_response(text)
        assert result[0]["PAT_ID"] == "Z1"

    def test_strips_trailing_whitespace(self):
        text = '[{"PAT_ID": "Z1"}]   \n'
        result = _parse_json_response(text)
        assert len(result) == 1

    def test_strips_markdown_json_fence(self):
        text = '```json\n[{"PAT_ID": "Z1"}]\n```'
        result = _parse_json_response(text)
        assert result[0]["PAT_ID"] == "Z1"

    def test_strips_markdown_plain_fence(self):
        text = '```\n[{"PAT_ID": "Z1"}]\n```'
        result = _parse_json_response(text)
        assert result[0]["PAT_ID"] == "Z1"

    def test_handles_leading_text_before_array(self):
        text = 'Here is the data you requested:\n[{"PAT_ID": "Z1"}]'
        result = _parse_json_response(text)
        assert result[0]["PAT_ID"] == "Z1"

    def test_handles_trailing_text_after_array(self):
        text = '[{"PAT_ID": "Z1"}]\nDone.'
        result = _parse_json_response(text)
        assert result[0]["PAT_ID"] == "Z1"

    def test_handles_empty_array(self):
        result = _parse_json_response("[]")
        assert result == []

    def test_handles_nested_objects(self):
        text = '[{"PAT_ID": "Z1", "meta": {"age": 42}}]'
        result = _parse_json_response(text)
        assert result[0]["meta"]["age"] == 42

    def test_raises_for_empty_response(self):
        with pytest.raises(ValueError, match="does not contain a JSON array"):
            _parse_json_response("")

    def test_raises_for_whitespace_only_response(self):
        with pytest.raises(ValueError):
            _parse_json_response("   \n  ")

    def test_raises_when_no_brackets(self):
        with pytest.raises(ValueError, match="does not contain a JSON array"):
            _parse_json_response('{"PAT_ID": "Z1"}')

    def test_raises_for_json_object_not_array(self):
        # A plain object with no array brackets → raises "does not contain a JSON array"
        with pytest.raises(ValueError, match="does not contain a JSON array"):
            _parse_json_response('{"key": "value", "num": 42}')

    def test_raises_for_malformed_json(self):
        with pytest.raises((ValueError, json.JSONDecodeError)):
            _parse_json_response('[{"PAT_ID": "Z1"')  # unterminated

    def test_multiple_arrays_uses_outermost(self):
        # first [ is at index 0, last ] is the outer close
        text = '[{"codes": [1, 2, 3]}, {"codes": [4, 5]}]'
        result = _parse_json_response(text)
        assert len(result) == 2

    def test_large_array_preserved(self):
        rows = [{"id": i, "val": f"item_{i}"} for i in range(100)]
        text = json.dumps(rows)
        result = _parse_json_response(text)
        assert len(result) == 100

    def test_unicode_values_preserved(self):
        text = '[{"name": "Müller"}, {"name": "Ångström"}]'
        result = _parse_json_response(text)
        assert result[0]["name"] == "Müller"
        assert result[1]["name"] == "Ångström"


# ── _backoff_delay ────────────────────────────────────────────────────────────

class TestBackoffDelay:
    def test_attempt_0_returns_base_range(self):
        # base = 2.0 * 2^0 = 2.0; jitter adds up to 30% → range [2.0, 2.6]
        delay = _backoff_delay(0)
        assert 2.0 <= delay <= 2.0 * 1.3 + 0.001  # small float tolerance

    def test_attempt_1_doubles_base(self):
        # base = 2.0 * 2^1 = 4.0; jitter adds up to 30% → [4.0, 5.2]
        delay = _backoff_delay(1)
        assert 4.0 <= delay <= 4.0 * 1.3 + 0.001

    def test_attempt_2_quadruples_base(self):
        # base = 2.0 * 2^2 = 8.0
        delay = _backoff_delay(2)
        assert 8.0 <= delay <= 8.0 * 1.3 + 0.001

    def test_delay_increases_with_attempt(self):
        # Each attempt should produce a strictly larger minimum delay
        assert _backoff_delay(0) < _backoff_delay(2)

    def test_delay_is_positive(self):
        for attempt in range(4):
            assert _backoff_delay(attempt) > 0

    def test_jitter_produces_different_values(self):
        # With random jitter, repeated calls should not always be identical
        delays = [_backoff_delay(1) for _ in range(20)]
        assert len(set(delays)) > 1  # at least some variation
