"""
Cost Estimator — rough pre-generation token and cost estimates.

Called before generation starts so the user can confirm before spending money.
Uses the same estimate_row_count logic as the orchestrator, so the estimates
track actual generation targets.
"""
from __future__ import annotations

import math

# Pricing per 1M tokens (USD).  Keys are model name prefixes.
MODEL_PRICING: dict[str, dict[str, float]] = {
    "claude-opus-4":    {"input": 15.0,  "output": 75.0},
    "claude-opus-3-5":  {"input": 15.0,  "output": 75.0},
    "claude-sonnet-4":  {"input": 3.0,   "output": 15.0},
    "claude-sonnet-3-5":{"input": 3.0,   "output": 15.0},
    "claude-haiku-4":   {"input": 0.80,  "output": 4.0},
    "claude-haiku-3":   {"input": 0.25,  "output": 1.25},
}

# Conservative per-call token budgets.
# Input: system prompt (~200) + schema context (~600) + FK/extra context (~400)
_AVG_INPUT_TOKENS_PER_TABLE = 1200
# Output: average across all table widths and row targets (~60 tokens/row).
_AVG_OUTPUT_TOKENS_PER_ROW = 60

COST_GUARD_THRESHOLD_USD = 2.0


def _get_pricing(model: str) -> dict[str, float]:
    """Match model string to pricing entry by longest-prefix match."""
    best = None
    for prefix, pricing in MODEL_PRICING.items():
        if model.startswith(prefix):
            if best is None or len(prefix) > len(best[0]):
                best = (prefix, pricing)
    return best[1] if best else {"input": 3.0, "output": 15.0}


def estimate_total_cost(config: dict) -> dict:
    """
    Return a cost estimate dict before any API calls are made.

    Keys:
      estimated_rows          int
      estimated_input_tokens  int
      estimated_output_tokens int
      estimated_cost_usd      float
      num_batches             int
    """
    from .schema import GENERATION_PHASES
    from .id_registry import IdRegistry
    from .prompts.builder import estimate_row_count

    stub = IdRegistry()  # empty; estimate_row_count only needs config for most tables
    include_notes = config.get("include_notes", True)

    tables_per_batch = [
        t
        for phase in GENERATION_PHASES
        for t in phase["tables"]
        if include_notes or t != "HNO_NOTE_TEXT"
    ]

    total_rows_per_batch = sum(
        estimate_row_count(t, config, stub) for t in tables_per_batch
    )
    num_tables_per_batch = len(tables_per_batch)

    num_batches = math.ceil(config["patients"] / 20)

    total_input = num_batches * num_tables_per_batch * _AVG_INPUT_TOKENS_PER_TABLE
    total_output = num_batches * total_rows_per_batch * _AVG_OUTPUT_TOKENS_PER_ROW
    total_rows = num_batches * total_rows_per_batch

    pricing = _get_pricing(config.get("model", ""))
    cost = (total_input * pricing["input"] + total_output * pricing["output"]) / 1_000_000

    return {
        "estimated_rows": total_rows,
        "estimated_input_tokens": total_input,
        "estimated_output_tokens": total_output,
        "estimated_cost_usd": round(cost, 4),
        "num_batches": num_batches,
    }
