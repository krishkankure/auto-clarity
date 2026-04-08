"""
Prompt Builder — assembles table-specific Claude prompts.

Each prompt includes:
  1. User's scenario description
  2. Full column schema for the target table
  3. Available parent IDs from the ID Registry (FK constraints)
  4. Row count target + optional reproducibility seed
  5. Semantic extra_context from DataRegistry (encounter dates, ICD codes, etc.)
  6. Output format instructions (JSON only)
"""
from __future__ import annotations

from ..schema import get_schema
from ..id_registry import IdRegistry


def _format_column_schema(schema: dict) -> str:
    lines = []
    for col in schema["columns"]:
        parts = [
            f"  - {col['name']}",
            f"({col['type']})",
            "NULLABLE" if col["nullable"] else "NOT NULL",
        ]
        if col.get("key"):
            parts.append(f"[{col['key']}]")
        parts.append(f"— {col['description']}")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def _format_fk_constraints(schema: dict, id_registry: IdRegistry) -> str:
    if not schema["foreign_keys"]:
        return "This is a root/reference table with no foreign key constraints."

    MAX_INLINE = 30
    sections = []

    for fk in schema["foreign_keys"]:
        ref = fk["references"]
        available = id_registry.get_ids(ref["table"], ref["column"])

        if not available:
            sections.append(
                f"⚠ {fk['column']} → {ref['table']}.{ref['column']}: "
                "No parent IDs available (table may not have been generated yet)."
            )
            continue

        if len(available) <= MAX_INLINE:
            id_display = ", ".join(available)
        else:
            id_display = (
                ", ".join(available[:MAX_INLINE])
                + f" ... ({len(available)} total)"
            )

        sections.append(
            f"{fk['column']} → {ref['table']}.{ref['column']}\n"
            f"  Available values: [{id_display}]\n"
            "  You MUST only use values from this list."
        )

    return "\n\n".join(sections)


def _format_encounter_patient_map(id_registry: IdRegistry) -> str:
    csns = id_registry.get_ids("PAT_ENC", "PAT_ENC_CSN_ID")
    if not csns:
        return ""
    mappings = "\n".join(
        f"  CSN {csn} → PAT_ID {id_registry.get_patient_for_encounter(csn)}"
        for csn in csns
    )
    return f"\nEncounter-to-Patient mapping (use to set PAT_ID consistently):\n{mappings}"


def _format_extra_context(extra_context: dict) -> list[str]:
    """Format extra_context dict as prompt lines, handling multi-line values."""
    if not extra_context:
        return []
    parts = ["", "=== ADDITIONAL CONTEXT ==="]
    for k, v in extra_context.items():
        v_str = str(v)
        if "\n" in v_str:
            parts += [f"[{k}]", v_str]
        else:
            parts.append(f"{k}: {v_str}")
    return parts


def build_prompt(
    *,
    table_name: str,
    user_prompt: str,
    id_registry: IdRegistry,
    target_rows: int,
    extra_context: dict | None = None,
    seed: int | None = None,
) -> str:
    """Build the full prompt for generating a specific table."""
    schema = get_schema(table_name)

    parts = [
        "=== SCENARIO ===",
        "The user has requested the following clinical scenario:",
        f'"{user_prompt}"',
        "",
        "=== TABLE TO GENERATE ===",
        f"Table: {schema['name']}",
        f"Purpose: {schema['purpose']}",
        f"Grain: {schema['grain']}",
        "",
        "=== COLUMN SCHEMA (generate ALL of these columns) ===",
        _format_column_schema(schema),
        "",
        "=== FOREIGN KEY CONSTRAINTS ===",
        _format_fk_constraints(schema, id_registry),
    ]

    # Encounter-patient mapping for tables that reference PAT_ENC_CSN_ID
    if any(fk["column"] == "PAT_ENC_CSN_ID" for fk in schema["foreign_keys"]):
        enc_map = _format_encounter_patient_map(id_registry)
        if enc_map:
            parts.append(enc_map)

    # Generation hints
    hints = schema.get("generation_hints")
    if hints:
        parts += [
            "",
            "=== GENERATION HINTS ===",
            f"Typical row count: {hints['rows_per']}",
            f"Notes: {hints['notes']}",
        ]

    # Semantic extra context (encounter dates, ICD codes, procedures, meds, etc.)
    parts += _format_extra_context(extra_context or {})

    # Row count + optional seed + output format
    col_names = ", ".join(c["name"] for c in schema["columns"])
    seed_line = (
        f"Reproducibility seed: {seed}. Use it to guide consistent naming patterns "
        "and value distributions."
        if seed is not None
        else ""
    )

    parts += [
        "",
        "=== GENERATION INSTRUCTIONS ===",
        f"Generate exactly {target_rows} rows.",
        *([seed_line] if seed_line else []),
        "",
        "=== OUTPUT FORMAT ===",
        "Respond with ONLY a JSON array of objects.",
        f"Each object must have exactly these keys: {col_names}",
        "No markdown code fences. No explanation. No preamble. Just the JSON array.",
    ]

    return "\n".join(parts)


def estimate_row_count(table_name: str, config: dict, id_registry: IdRegistry) -> int:
    """Calculate a reasonable row count for a table given the config."""
    patients = config["patients"]
    encounters_per_patient = config["encounters_per_patient"]
    total_encounters = patients * encounters_per_patient
    hospital_encounters = max(1, round(total_encounters * 0.4))

    estimates = {
        "PATIENT": patients,
        "PATIENT_RACE": round(patients * 1.3),
        "PAT_ENC": total_encounters,
        "PAT_ENC_HSP": hospital_encounters,
        "HSP_ACCT_DX_LIST": hospital_encounters * 3,
        "PROBLEM_LIST": patients * 4,
        "ALLERGY": round(patients * 1.5),
        "HNO_INFO": round(total_encounters * 0.8),
        "HNO_NOTE_TEXT": round(total_encounters * 0.8),
        "ORDER_PROC": round(total_encounters * 2),
        "ORDER_RESULTS": round(total_encounters * 6),
        "ORDER_MED": round(total_encounters * 2.5),
        "IP_FLWSHT_REC": hospital_encounters * 2,
        "IP_FLWSHT_MEAS": hospital_encounters * 10,
        "IP_FLO_GP_DATA": 8,
        "V_PAT_ADT_LOCATION_HX": hospital_encounters * 2,
        "EDG_CURRENT_ICD10": min(40, max(15, patients * 3)),
        "CLARITY_EAP": min(25, max(10, patients * 2)),
    }
    return estimates.get(table_name, patients)
