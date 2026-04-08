"""
Unit tests for DataRegistry (context_builder.py).

Tests cover:
- ingestion of each supported table
- get_hospital_csns classification
- all format_* context builder methods
- clear() lifecycle
"""
import pytest

from clarity_synth.context_builder import DataRegistry, HOSPITAL_ENC_TYPES


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _pat_enc_rows(csn_enc_types: list[tuple[int, int, str]]) -> list[dict]:
    """Build minimal PAT_ENC rows: [(csn, enc_type, pat_id), ...]"""
    return [
        {
            "PAT_ENC_CSN_ID": csn,
            "PAT_ID": pat_id,
            "ENC_TYPE_C": enc_type,
            "CONTACT_DATE": f"2024-0{(csn % 9) + 1}-01",
            "PAT_ENC_DATE_REAL": 67000.0,
        }
        for csn, enc_type, pat_id in csn_enc_types
    ]


# ── Ingestion / classification ────────────────────────────────────────────────

class TestHospitalClassification:
    def test_enc_type_2_is_hospital(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1001, 2, "P1")]))
        assert "1001" in dr.get_hospital_csns()

    def test_enc_type_3_is_hospital(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1002, 3, "P1")]))
        assert "1002" in dr.get_hospital_csns()

    def test_enc_type_4_is_hospital(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1003, 4, "P1")]))
        assert "1003" in dr.get_hospital_csns()

    def test_enc_type_1_is_not_hospital(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1004, 1, "P1")]))
        assert "1004" not in dr.get_hospital_csns()

    def test_enc_type_5_is_not_hospital(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1005, 5, "P1")]))
        assert "1005" not in dr.get_hospital_csns()

    def test_mixed_encounter_types(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([
            (2001, 1, "P1"),  # outpatient
            (2002, 2, "P2"),  # inpatient → hospital
            (2003, 3, "P3"),  # ED → hospital
            (2004, 5, "P1"),  # telephone
        ]))
        hosp = dr.get_hospital_csns()
        assert "2002" in hosp
        assert "2003" in hosp
        assert "2001" not in hosp
        assert "2004" not in hosp

    def test_hospital_enc_types_constant(self):
        assert HOSPITAL_ENC_TYPES == frozenset({2, 3, 4})


# ── format_hospital_csn_constraint ───────────────────────────────────────────

class TestFormatHospitalCsnConstraint:
    def test_returns_empty_string_with_no_encounters(self):
        dr = DataRegistry()
        assert dr.format_hospital_csn_constraint() == ""

    def test_returns_empty_string_with_no_hospital_encounters(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1001, 1, "P1")]))
        assert dr.format_hospital_csn_constraint() == ""

    def test_contains_hospital_csns(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(2001, 2, "P1"), (2002, 3, "P2")]))
        result = dr.format_hospital_csn_constraint()
        assert "2001" in result
        assert "2002" in result

    def test_contains_critical_warning(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(3001, 2, "P1")]))
        result = dr.format_hospital_csn_constraint()
        assert "CRITICAL" in result
        assert "Do NOT" in result


# ── format_encounter_windows ──────────────────────────────────────────────────

class TestFormatEncounterWindows:
    def test_returns_empty_string_with_no_data(self):
        dr = DataRegistry()
        assert dr.format_encounter_windows() == ""

    def test_includes_all_encounter_csns(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([
            (1001, 1, "P1"),
            (1002, 2, "P2"),
        ]))
        result = dr.format_encounter_windows()
        assert "1001" in result
        assert "1002" in result

    def test_hospital_only_filter(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([
            (1001, 1, "P1"),  # outpatient
            (1002, 2, "P2"),  # inpatient
        ]))
        result = dr.format_encounter_windows(hospital_only=True)
        assert "1002" in result
        assert "1001" not in result

    def test_includes_admit_disch_after_pat_enc_hsp_ingest(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(5001, 2, "P1")]))
        dr.ingest("PAT_ENC_HSP", [
            {
                "PAT_ENC_CSN_ID": 5001,
                "HOSP_ADMSN_TIME": "2024-03-01 10:00",
                "HOSP_DISCH_TIME": "2024-03-05 14:00",
            }
        ])
        result = dr.format_encounter_windows(hospital_only=True)
        assert "2024-03-01" in result
        assert "2024-03-05" in result


# ── format_icd10_reference ────────────────────────────────────────────────────

class TestFormatIcd10Reference:
    def test_returns_empty_string_with_no_data(self):
        dr = DataRegistry()
        assert dr.format_icd10_reference() == ""

    def test_includes_dx_id_and_code(self):
        dr = DataRegistry()
        dr.ingest("EDG_CURRENT_ICD10", [
            {"DX_ID": "101", "DX_CODE": "I50.9", "DX_NAME": "Heart failure, unspecified"},
            {"DX_ID": "102", "DX_CODE": "E11.9", "DX_NAME": "Type 2 diabetes mellitus"},
        ])
        result = dr.format_icd10_reference()
        assert "101" in result
        assert "I50.9" in result
        assert "E11.9" in result

    def test_respects_limit_parameter(self):
        dr = DataRegistry()
        rows = [{"DX_ID": str(i), "DX_CODE": f"Z{i:02d}", "DX_NAME": f"Dx{i}"} for i in range(50)]
        dr.ingest("EDG_CURRENT_ICD10", rows)
        result = dr.format_icd10_reference(limit=5)
        assert "Z00" in result
        assert "Z04" in result
        # DX_ID 5+ (Z05) should not appear if limit=5
        assert result.count("DX_ID=") == 5


# ── format_procedure_reference ────────────────────────────────────────────────

class TestFormatProcedureReference:
    def test_returns_empty_string_with_no_data(self):
        dr = DataRegistry()
        assert dr.format_procedure_reference() == ""

    def test_includes_proc_id_and_code(self):
        dr = DataRegistry()
        dr.ingest("CLARITY_EAP", [
            {"PROC_ID": "201", "PROC_CODE": "93000", "PROC_NAME": "ECG"},
            {"PROC_ID": "202", "PROC_CODE": "71046", "PROC_NAME": "Chest X-Ray"},
        ])
        result = dr.format_procedure_reference()
        assert "201" in result
        assert "93000" in result
        assert "ECG" in result


# ── format_meds_by_encounter ──────────────────────────────────────────────────

class TestFormatMedsByEncounter:
    def test_returns_empty_string_with_no_data(self):
        dr = DataRegistry()
        assert dr.format_meds_by_encounter() == ""

    def test_includes_med_name_and_csn(self):
        dr = DataRegistry()
        dr.ingest("ORDER_MED", [
            {"PAT_ENC_CSN_ID": "1001", "MED_NAME": "Lisinopril", "DOSE": "10", "DOSE_UNIT": "mg"},
            {"PAT_ENC_CSN_ID": "1001", "MED_NAME": "Metoprolol", "DOSE": "25", "DOSE_UNIT": "mg"},
        ])
        result = dr.format_meds_by_encounter()
        assert "1001" in result
        assert "Lisinopril" in result
        assert "Metoprolol" in result

    def test_groups_by_encounter(self):
        dr = DataRegistry()
        dr.ingest("ORDER_MED", [
            {"PAT_ENC_CSN_ID": "1001", "MED_NAME": "DrugA", "DOSE": None, "DOSE_UNIT": None},
            {"PAT_ENC_CSN_ID": "1002", "MED_NAME": "DrugB", "DOSE": None, "DOSE_UNIT": None},
        ])
        result = dr.format_meds_by_encounter()
        assert "CSN 1001" in result
        assert "CSN 1002" in result


# ── format_order_timestamps ───────────────────────────────────────────────────

class TestFormatOrderTimestamps:
    def test_returns_empty_string_with_no_data(self):
        dr = DataRegistry()
        assert dr.format_order_timestamps() == ""

    def test_includes_order_id_and_time(self):
        dr = DataRegistry()
        dr.ingest("ORDER_PROC", [
            {
                "ORDER_ID": "5001",
                "PAT_ENC_CSN_ID": "1001",
                "ORDER_TIME": "2024-01-01 09:00",
                "PROC_NAME": "CBC",
            }
        ])
        result = dr.format_order_timestamps()
        assert "5001" in result
        assert "2024-01-01 09:00" in result
        assert "CBC" in result


# ── format_problems_for_notes ────────────────────────────────────────────────

class TestFormatProblemsForNotes:
    def test_returns_empty_string_with_no_data(self):
        dr = DataRegistry()
        assert dr.format_problems_for_notes() == ""

    def test_includes_active_problems(self):
        dr = DataRegistry()
        dr.ingest("PROBLEM_LIST", [
            {"PAT_ID": "P1", "PROBLEM_NAME": "Hypertension", "STATUS_C": 1},
            {"PAT_ID": "P1", "PROBLEM_NAME": "Heart Failure", "STATUS_C": 1},
        ])
        result = dr.format_problems_for_notes()
        assert "P1" in result
        assert "Hypertension" in result
        assert "Heart Failure" in result

    def test_returns_empty_if_only_inactive_problems(self):
        dr = DataRegistry()
        # STATUS_C=2 is typically resolved/inactive
        dr.ingest("PROBLEM_LIST", [
            {"PAT_ID": "P1", "PROBLEM_NAME": "Resolved Condition", "STATUS_C": 2},
        ])
        # All problems have STATUS_C=2, so no active ones
        result = dr.format_problems_for_notes()
        # Should be empty or contain no entries
        assert result == "" or "P1" not in result


# ── clear ─────────────────────────────────────────────────────────────────────

class TestClear:
    def test_clear_resets_all_state(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1001, 2, "P1")]))
        dr.ingest("EDG_CURRENT_ICD10", [{"DX_ID": "1", "DX_CODE": "I50.9", "DX_NAME": "HF"}])
        dr.ingest("ORDER_MED", [{"PAT_ENC_CSN_ID": "1001", "MED_NAME": "X", "DOSE": None, "DOSE_UNIT": None}])

        assert dr.get_hospital_csns()
        assert dr.format_icd10_reference()
        assert dr.format_meds_by_encounter()

        dr.clear()

        assert dr.get_hospital_csns() == []
        assert dr.format_hospital_csn_constraint() == ""
        assert dr.format_icd10_reference() == ""
        assert dr.format_meds_by_encounter() == ""
        assert dr.format_encounter_windows() == ""

    def test_ingest_after_clear_works(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", _pat_enc_rows([(1001, 2, "P1")]))
        dr.clear()
        dr.ingest("PAT_ENC", _pat_enc_rows([(2001, 3, "P2")]))
        hosp = dr.get_hospital_csns()
        assert "2001" in hosp
        assert "1001" not in hosp


# ── Unknown table ─────────────────────────────────────────────────────────────

class TestUnknownTable:
    def test_ingest_unknown_table_is_no_op(self):
        dr = DataRegistry()
        dr.ingest("SOME_UNKNOWN_TABLE", [{"col": "val"}])
        # Should not raise; state should remain empty
        assert dr.get_hospital_csns() == []

    def test_ingest_empty_rows_is_no_op(self):
        dr = DataRegistry()
        dr.ingest("PAT_ENC", [])
        assert dr.get_hospital_csns() == []
