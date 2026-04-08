"""
Schema Registry — single source of truth for all Clarity table definitions.

Every module in the system reads from here:
  - Prompt Builder: column names, types, descriptions, generation hints
  - PSV Writer: column order for headers
  - ID Registry: primary/foreign key declarations
  - Orchestrator: dependency graph for generation ordering

Schema dict shape
-----------------
{
    "name": str,
    "purpose": str,
    "grain": str,
    "primary_key": list[str],
    "foreign_keys": list[{"column": str, "references": {"table": str, "column": str}}],
    "columns": list[{"name": str, "type": str, "nullable": bool, "key": str, "description": str}],
    "generation_hints": {"rows_per": str, "notes": str},
}
"""

from .tables.patient import PATIENT
from .tables.patient_race import PATIENT_RACE
from .tables.pat_enc import PAT_ENC
from .tables.pat_enc_hsp import PAT_ENC_HSP
from .tables.hsp_acct_dx_list import HSP_ACCT_DX_LIST
from .tables.problem_list import PROBLEM_LIST
from .tables.allergy import ALLERGY
from .tables.hno_info import HNO_INFO
from .tables.hno_note_text import HNO_NOTE_TEXT
from .tables.order_proc import ORDER_PROC
from .tables.order_results import ORDER_RESULTS
from .tables.order_med import ORDER_MED
from .tables.ip_flwsht_rec import IP_FLWSHT_REC
from .tables.ip_flwsht_meas import IP_FLWSHT_MEAS
from .tables.ip_flo_gp_data import IP_FLO_GP_DATA
from .tables.v_pat_adt_location_hx import V_PAT_ADT_LOCATION_HX
from .tables.edg_current_icd10 import EDG_CURRENT_ICD10
from .tables.clarity_eap import CLARITY_EAP

# ── All table schemas keyed by name ──────────────────────────────────────────
TABLES: dict = {
    "PATIENT": PATIENT,
    "PATIENT_RACE": PATIENT_RACE,
    "PAT_ENC": PAT_ENC,
    "PAT_ENC_HSP": PAT_ENC_HSP,
    "HSP_ACCT_DX_LIST": HSP_ACCT_DX_LIST,
    "PROBLEM_LIST": PROBLEM_LIST,
    "ALLERGY": ALLERGY,
    "HNO_INFO": HNO_INFO,
    "HNO_NOTE_TEXT": HNO_NOTE_TEXT,
    "ORDER_PROC": ORDER_PROC,
    "ORDER_RESULTS": ORDER_RESULTS,
    "ORDER_MED": ORDER_MED,
    "IP_FLWSHT_REC": IP_FLWSHT_REC,
    "IP_FLWSHT_MEAS": IP_FLWSHT_MEAS,
    "IP_FLO_GP_DATA": IP_FLO_GP_DATA,
    "V_PAT_ADT_LOCATION_HX": V_PAT_ADT_LOCATION_HX,
    "EDG_CURRENT_ICD10": EDG_CURRENT_ICD10,
    "CLARITY_EAP": CLARITY_EAP,
}

# ── Dependency graph: generation phases ───────────────────────────────────────
# Tables within the same phase can run in parallel.
# Phases are strictly sequential.
GENERATION_PHASES: list[dict] = [
    # Phase 1: Root + reference tables (no dependencies)
    {"phase": 1, "label": "Root and reference tables", "tables": ["PATIENT", "EDG_CURRENT_ICD10", "CLARITY_EAP"]},
    # Phase 2: Patient-level children
    {"phase": 2, "label": "Patient-level extensions", "tables": ["PATIENT_RACE", "PROBLEM_LIST", "ALLERGY"]},
    # Phase 3: Encounter spine
    {"phase": 3, "label": "Encounter spine", "tables": ["PAT_ENC"]},
    # Phase 4: Encounter children
    {
        "phase": 4,
        "label": "Encounter children",
        "tables": ["PAT_ENC_HSP", "HNO_INFO", "ORDER_PROC", "ORDER_MED", "IP_FLWSHT_REC", "V_PAT_ADT_LOCATION_HX"],
    },
    # Phase 5: Grandchild tables
    {
        "phase": 5,
        "label": "Grandchild tables",
        "tables": ["HSP_ACCT_DX_LIST", "HNO_NOTE_TEXT", "ORDER_RESULTS", "IP_FLWSHT_MEAS"],
    },
    # Phase 6: Metadata
    {"phase": 6, "label": "Metadata tables", "tables": ["IP_FLO_GP_DATA"]},
]


def get_generation_order() -> list[str]:
    """Return a flat ordered list of table names for sequential generation."""
    return [table for phase in GENERATION_PHASES for table in phase["tables"]]


def get_column_names(table_name: str) -> list[str]:
    """Return column names for a table (used by PSV writer for headers)."""
    schema = TABLES.get(table_name)
    if schema is None:
        raise ValueError(f"Unknown table: {table_name}")
    return [c["name"] for c in schema["columns"]]


def get_schema(table_name: str) -> dict:
    """Return the schema definition for a table."""
    schema = TABLES.get(table_name)
    if schema is None:
        raise ValueError(f"Unknown table: {table_name}")
    return schema


def get_all_table_names() -> list[str]:
    """List all table names."""
    return list(TABLES.keys())
