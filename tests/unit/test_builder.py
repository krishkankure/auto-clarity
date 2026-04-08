"""
Unit tests for prompt builder (prompts/builder.py).
"""
import pytest

from clarity_synth.id_registry import IdRegistry
from clarity_synth.prompts.builder import build_prompt, estimate_row_count


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build(table_name, *, patients=5, enc_per_patient=3, **kwargs):
    registry = kwargs.pop("registry", IdRegistry())
    return build_prompt(
        table_name=table_name,
        user_prompt=kwargs.pop("user_prompt", "test scenario"),
        id_registry=registry,
        target_rows=kwargs.pop("target_rows", patients),
        **kwargs,
    )


# ── Prompt content ────────────────────────────────────────────────────────────

class TestBuildPrompt:
    def test_includes_all_column_names_for_patient(self):
        prompt = _build("PATIENT", user_prompt="5 cardiology patients with heart failure", target_rows=5)
        assert "PATIENT" in prompt
        assert "PAT_ID" in prompt
        assert "BIRTH_DATE" in prompt
        assert "LAST_NAME" in prompt
        assert "5 cardiology patients with heart failure" in prompt
        assert "Generate exactly 5 rows" in prompt
        assert "JSON array" in prompt

    def test_includes_user_prompt_verbatim(self):
        prompt = _build("PATIENT", user_prompt="10 oncology patients with lung cancer")
        assert "10 oncology patients with lung cancer" in prompt

    def test_includes_fk_constraints_with_parent_ids(self):
        registry = IdRegistry()
        registry.register_ids("PATIENT", "PAT_ID", ["Z1", "Z2"])
        prompt = _build("PAT_ENC", registry=registry)
        assert "Z1" in prompt
        assert "Z2" in prompt
        assert "MUST only use values from this list" in prompt

    def test_truncates_large_fk_list_with_count(self):
        registry = IdRegistry()
        # Register 40 IDs — above the MAX_INLINE of 30
        registry.register_ids("PATIENT", "PAT_ID", [f"Z{i}" for i in range(40)])
        prompt = _build("PAT_ENC", registry=registry)
        assert "40 total" in prompt

    def test_root_table_has_no_fk_constraints_message(self):
        prompt = _build("PATIENT")
        assert "no foreign key constraints" in prompt

    def test_missing_parent_ids_shows_warning(self):
        registry = IdRegistry()
        # No parent IDs registered for PATIENT
        prompt = _build("PAT_ENC", registry=registry)
        assert "No parent IDs available" in prompt

    def test_includes_encounter_patient_mapping_for_csn_child_tables(self):
        registry = IdRegistry()
        registry.register_table("PAT_ENC", [
            {"PAT_ENC_CSN_ID": 1001, "PAT_ID": "Z1", "PAT_ENC_DATE_REAL": 67000, "CONTACT_DATE": "2024-01-01"},
            {"PAT_ENC_CSN_ID": 1002, "PAT_ID": "Z2", "PAT_ENC_DATE_REAL": 67001, "CONTACT_DATE": "2024-01-02"},
        ])
        prompt = _build("HNO_INFO", registry=registry)
        assert "CSN 1001" in prompt
        assert "PAT_ID Z1" in prompt

    def test_no_encounter_mapping_for_tables_without_csn_fk(self):
        registry = IdRegistry()
        registry.register_table("PAT_ENC", [
            {"PAT_ENC_CSN_ID": 1001, "PAT_ID": "Z1", "PAT_ENC_DATE_REAL": 67000, "CONTACT_DATE": "2024-01-01"},
        ])
        prompt = _build("PATIENT", registry=registry)
        assert "Encounter-to-Patient mapping" not in prompt

    def test_includes_generation_hints(self):
        prompt = _build("PAT_ENC")
        assert "GENERATION HINTS" in prompt

    def test_exact_row_count_in_instructions(self):
        prompt = _build("PATIENT", target_rows=17)
        assert "Generate exactly 17 rows" in prompt

    def test_seed_included_in_prompt_when_provided(self):
        prompt = _build("PATIENT", target_rows=5, seed=42)
        assert "42" in prompt
        assert "seed" in prompt.lower() or "Seed" in prompt

    def test_no_seed_line_when_seed_is_none(self):
        prompt = _build("PATIENT", target_rows=5, seed=None)
        assert "Reproducibility seed" not in prompt

    def test_extra_context_single_line_values_appear_in_prompt(self):
        extra = {"Hospital-encounter constraint": "Only these CSNs: 1001, 1002"}
        prompt = _build("PAT_ENC_HSP", extra_context=extra, target_rows=2)
        assert "Hospital-encounter constraint" in prompt
        assert "Only these CSNs: 1001, 1002" in prompt

    def test_extra_context_multiline_values_appear_in_prompt(self):
        extra = {"Encounter windows": "CSN 1001: date=2024-01-01\nCSN 1002: date=2024-02-01"}
        prompt = _build("ORDER_PROC", extra_context=extra, target_rows=4)
        assert "Encounter windows" in prompt
        assert "CSN 1001" in prompt
        assert "CSN 1002" in prompt

    def test_extra_context_none_does_not_crash(self):
        prompt = _build("PATIENT", extra_context=None, target_rows=5)
        assert "SCENARIO" in prompt

    def test_output_format_section_present(self):
        prompt = _build("PATIENT")
        assert "OUTPUT FORMAT" in prompt
        assert "JSON array" in prompt
        assert "No markdown" in prompt or "No preamble" in prompt

    def test_column_names_listed_in_output_format(self):
        prompt = _build("PATIENT")
        # The output format section should list the column keys
        assert "PAT_ID" in prompt
        assert "BIRTH_DATE" in prompt


# ── estimate_row_count ────────────────────────────────────────────────────────

class TestEstimateRowCount:
    def _cfg(self, patients=10, enc=3):
        return {"patients": patients, "encounters_per_patient": enc}

    def test_patient_table_returns_patient_count(self):
        assert estimate_row_count("PATIENT", self._cfg(patients=10), IdRegistry()) == 10

    def test_patient_race_is_130_percent_of_patients(self):
        result = estimate_row_count("PATIENT_RACE", self._cfg(patients=10), IdRegistry())
        assert result == 13  # round(10 * 1.3)

    def test_pat_enc_returns_total_encounters(self):
        assert estimate_row_count("PAT_ENC", self._cfg(patients=10, enc=3), IdRegistry()) == 30

    def test_pat_enc_hsp_is_40_percent_of_encounters(self):
        result = estimate_row_count("PAT_ENC_HSP", self._cfg(patients=10, enc=5), IdRegistry())
        assert result == 20  # 50 * 0.4

    def test_hsp_acct_dx_list_is_3x_hospital_encounters(self):
        result = estimate_row_count("HSP_ACCT_DX_LIST", self._cfg(patients=10, enc=5), IdRegistry())
        assert result == 60  # 20 hosp * 3

    def test_problem_list_is_4x_patients(self):
        assert estimate_row_count("PROBLEM_LIST", self._cfg(patients=10), IdRegistry()) == 40

    def test_allergy_is_1_5x_patients(self):
        result = estimate_row_count("ALLERGY", self._cfg(patients=10), IdRegistry())
        assert result == 15  # round(10 * 1.5)

    def test_order_proc_is_2x_encounters(self):
        result = estimate_row_count("ORDER_PROC", self._cfg(patients=10, enc=3), IdRegistry())
        assert result == 60  # 30 * 2

    def test_order_results_is_6x_encounters(self):
        result = estimate_row_count("ORDER_RESULTS", self._cfg(patients=10, enc=3), IdRegistry())
        assert result == 180  # 30 * 6

    def test_order_med_is_2_5x_encounters(self):
        result = estimate_row_count("ORDER_MED", self._cfg(patients=10, enc=3), IdRegistry())
        assert result == 75  # round(30 * 2.5)

    def test_ip_flo_gp_data_is_fixed_at_8(self):
        assert estimate_row_count("IP_FLO_GP_DATA", self._cfg(patients=100, enc=5), IdRegistry()) == 8

    def test_edg_current_icd10_capped_at_40(self):
        result = estimate_row_count("EDG_CURRENT_ICD10", self._cfg(patients=100), IdRegistry())
        assert result == 40

    def test_clarity_eap_capped_at_25(self):
        result = estimate_row_count("CLARITY_EAP", self._cfg(patients=100), IdRegistry())
        assert result == 25

    def test_unknown_table_returns_patient_count(self):
        result = estimate_row_count("SOME_NEW_TABLE", self._cfg(patients=7), IdRegistry())
        assert result == 7
