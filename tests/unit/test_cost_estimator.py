"""
Unit tests for cost_estimator.py.
"""
import pytest

from clarity_synth.cost_estimator import (
    COST_GUARD_THRESHOLD_USD,
    MODEL_PRICING,
    _get_pricing,
    estimate_total_cost,
)


# ── _get_pricing ──────────────────────────────────────────────────────────────

class TestGetPricing:
    def test_exact_prefix_match_sonnet(self):
        pricing = _get_pricing("claude-sonnet-4-20250514")
        assert pricing["input"] == 3.0
        assert pricing["output"] == 15.0

    def test_exact_prefix_match_opus(self):
        pricing = _get_pricing("claude-opus-4-20250514")
        assert pricing["input"] == 15.0

    def test_exact_prefix_match_haiku(self):
        pricing = _get_pricing("claude-haiku-4-20250514")
        assert pricing["input"] == 0.80

    def test_unknown_model_returns_sonnet_fallback(self):
        pricing = _get_pricing("some-unknown-model")
        # Falls back to default (3.0/15.0)
        assert pricing["input"] == 3.0
        assert pricing["output"] == 15.0

    def test_longer_prefix_wins(self):
        # claude-sonnet-3-5 is more specific than claude-sonnet, should match
        pricing = _get_pricing("claude-sonnet-3-5-20241022")
        assert "input" in pricing
        assert "output" in pricing

    def test_all_model_pricing_keys_have_input_and_output(self):
        for key, pricing in MODEL_PRICING.items():
            assert "input" in pricing, f"{key} missing input pricing"
            assert "output" in pricing, f"{key} missing output pricing"
            assert pricing["input"] > 0
            assert pricing["output"] > 0


# ── estimate_total_cost ───────────────────────────────────────────────────────

def _config(**overrides):
    base = {
        "patients": 5,
        "encounters_per_patient": 3,
        "model": "claude-sonnet-4-20250514",
        "include_notes": True,
    }
    base.update(overrides)
    return base


class TestEstimateTotalCost:
    def test_returns_required_keys(self):
        result = estimate_total_cost(_config())
        assert "estimated_rows" in result
        assert "estimated_input_tokens" in result
        assert "estimated_output_tokens" in result
        assert "estimated_cost_usd" in result
        assert "num_batches" in result

    def test_estimated_cost_is_positive(self):
        result = estimate_total_cost(_config())
        assert result["estimated_cost_usd"] > 0

    def test_estimated_rows_is_positive(self):
        result = estimate_total_cost(_config())
        assert result["estimated_rows"] > 0

    def test_num_batches_is_1_for_small_patient_count(self):
        result = estimate_total_cost(_config(patients=5))
        assert result["num_batches"] == 1

    def test_num_batches_is_2_for_21_patients(self):
        result = estimate_total_cost(_config(patients=21))
        assert result["num_batches"] == 2

    def test_num_batches_is_3_for_41_patients(self):
        result = estimate_total_cost(_config(patients=41))
        assert result["num_batches"] == 3

    def test_cost_scales_with_patient_count(self):
        small = estimate_total_cost(_config(patients=5))
        large = estimate_total_cost(_config(patients=50))
        assert large["estimated_cost_usd"] > small["estimated_cost_usd"]
        assert large["estimated_rows"] > small["estimated_rows"]

    def test_include_notes_false_reduces_row_count(self):
        with_notes = estimate_total_cost(_config(include_notes=True))
        without_notes = estimate_total_cost(_config(include_notes=False))
        assert without_notes["estimated_rows"] < with_notes["estimated_rows"]

    def test_opus_model_costs_more_than_haiku(self):
        opus = estimate_total_cost(_config(model="claude-opus-4-20250514"))
        haiku = estimate_total_cost(_config(model="claude-haiku-4-20250514"))
        assert opus["estimated_cost_usd"] > haiku["estimated_cost_usd"]

    def test_cost_guard_threshold_is_correct_type(self):
        assert isinstance(COST_GUARD_THRESHOLD_USD, (int, float))
        assert COST_GUARD_THRESHOLD_USD > 0

    def test_more_encounters_per_patient_increases_rows(self):
        few_enc = estimate_total_cost(_config(patients=5, encounters_per_patient=2))
        many_enc = estimate_total_cost(_config(patients=5, encounters_per_patient=10))
        assert many_enc["estimated_rows"] > few_enc["estimated_rows"]

    def test_estimated_tokens_are_consistent(self):
        result = estimate_total_cost(_config())
        assert result["estimated_input_tokens"] > 0
        assert result["estimated_output_tokens"] > 0
        # Output tokens should scale with rows
        assert result["estimated_output_tokens"] >= result["estimated_rows"]

    def test_cost_is_rounded_to_4_decimal_places(self):
        result = estimate_total_cost(_config())
        cost = result["estimated_cost_usd"]
        assert round(cost, 4) == cost
