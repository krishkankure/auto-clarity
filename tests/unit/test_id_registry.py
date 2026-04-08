"""
Unit tests for IdRegistry (id_registry.py).
"""
import pytest

from clarity_synth.id_registry import IdRegistry


@pytest.fixture
def registry():
    return IdRegistry()


# ── register_ids / get_ids / has_id ──────────────────────────────────────────

class TestRegisterIdsGetIdsHasId:
    def test_register_and_retrieve_ids(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1000001", "Z1000002"])
        assert set(registry.get_ids("PATIENT", "PAT_ID")) == {"Z1000001", "Z1000002"}

    def test_returns_empty_list_for_unknown_table(self, registry):
        assert registry.get_ids("FAKE", "FAKE_COL") == []

    def test_returns_empty_list_for_unknown_column(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1"])
        assert registry.get_ids("PATIENT", "UNKNOWN_COL") == []

    def test_deduplicates_ids(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1", "Z1", "Z2"])
        assert len(registry.get_ids("PATIENT", "PAT_ID")) == 2

    def test_accumulates_across_multiple_calls(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1", "Z2"])
        registry.register_ids("PATIENT", "PAT_ID", ["Z3", "Z4"])
        assert set(registry.get_ids("PATIENT", "PAT_ID")) == {"Z1", "Z2", "Z3", "Z4"}

    def test_has_id_true_for_registered(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1"])
        assert registry.has_id("PATIENT", "PAT_ID", "Z1") is True
        assert registry.has_id("PATIENT", "PAT_ID", "Z999") is False

    def test_numeric_ids_converted_to_strings(self, registry):
        registry.register_ids("PAT_ENC", "PAT_ENC_CSN_ID", [100001, 100002])
        assert registry.has_id("PAT_ENC", "PAT_ENC_CSN_ID", "100001") is True
        assert registry.has_id("PAT_ENC", "PAT_ENC_CSN_ID", 100001) is True

    def test_has_id_false_for_empty_registry(self, registry):
        assert registry.has_id("PATIENT", "PAT_ID", "Z1") is False

    def test_register_ids_for_different_columns_same_table(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1"])
        registry.register_ids("PATIENT", "PAT_MRN_ID", ["MRN1"])
        assert registry.has_id("PATIENT", "PAT_ID", "Z1")
        assert registry.has_id("PATIENT", "PAT_MRN_ID", "MRN1")
        assert not registry.has_id("PATIENT", "PAT_ID", "MRN1")


# ── register_table ────────────────────────────────────────────────────────────

class TestRegisterTable:
    def test_registers_all_column_values(self, registry):
        rows = [
            {"PAT_ID": "Z1", "PAT_MRN_ID": "MRN1", "BIRTH_DATE": "1990-01-01"},
            {"PAT_ID": "Z2", "PAT_MRN_ID": "MRN2", "BIRTH_DATE": "1985-06-15"},
        ]
        registry.register_table("PATIENT", rows)
        assert set(registry.get_ids("PATIENT", "PAT_ID")) == {"Z1", "Z2"}
        assert set(registry.get_ids("PATIENT", "PAT_MRN_ID")) == {"MRN1", "MRN2"}

    def test_skips_none_values(self, registry):
        rows = [{"PAT_ID": "Z1", "DEATH_DATE": None}]
        registry.register_table("PATIENT", rows)
        assert registry.has_id("PATIENT", "PAT_ID", "Z1")
        assert not registry.has_id("PATIENT", "DEATH_DATE", "None")

    def test_skips_empty_string_values(self, registry):
        rows = [{"PAT_ID": "Z1", "ZIP": ""}]
        registry.register_table("PATIENT", rows)
        assert not registry.has_id("PATIENT", "ZIP", "")

    def test_builds_encounter_patient_map(self, registry):
        rows = [
            {"PAT_ENC_CSN_ID": 100001, "PAT_ID": "Z1"},
            {"PAT_ENC_CSN_ID": 100002, "PAT_ID": "Z2"},
        ]
        registry.register_table("PAT_ENC", rows)
        assert registry.get_patient_for_encounter(100001) == "Z1"
        assert registry.get_patient_for_encounter(100002) == "Z2"

    def test_builds_har_encounter_map(self, registry):
        rows = [{"PAT_ENC_CSN_ID": 100001, "HSP_ACCOUNT_ID": 500001, "PAT_ID": "Z1"}]
        registry.register_table("PAT_ENC_HSP", rows)
        assert registry.get_encounter_for_har(500001) == "100001"

    def test_builds_note_encounter_map(self, registry):
        rows = [{"NOTE_ID": "N001", "PAT_ENC_CSN_ID": 100001, "PAT_ID": "Z1"}]
        registry.register_table("HNO_INFO", rows)
        assert registry.get_encounter_for_note("N001") == "100001"

    def test_builds_order_encounter_map(self, registry):
        rows = [{"ORDER_ID": "O001", "PAT_ENC_CSN_ID": 100001, "PAT_ID": "Z1"}]
        registry.register_table("ORDER_PROC", rows)
        assert registry.get_encounter_for_order("O001") == "100001"

    def test_builds_fsd_encounter_map(self, registry):
        rows = [{"FSD_ID": "F001", "PAT_ENC_CSN_ID": 100001, "PAT_ID": "Z1"}]
        registry.register_table("IP_FLWSHT_REC", rows)
        assert registry.get_encounter_for_fsd("F001") == "100001"

    def test_handles_empty_rows(self, registry):
        registry.register_table("PATIENT", [])
        assert registry.get_ids("PATIENT", "PAT_ID") == []

    def test_multiple_tables_independent(self, registry):
        registry.register_table("PATIENT", [{"PAT_ID": "Z1", "PAT_MRN_ID": "MRN1"}])
        registry.register_table("PAT_ENC", [{"PAT_ENC_CSN_ID": 1001, "PAT_ID": "Z1"}])
        assert registry.has_id("PATIENT", "PAT_ID", "Z1")
        assert registry.has_id("PAT_ENC", "PAT_ENC_CSN_ID", "1001")
        assert not registry.has_id("PATIENT", "PAT_ENC_CSN_ID", "1001")


# ── Relationship lookups ──────────────────────────────────────────────────────

class TestRelationshipLookups:
    @pytest.fixture(autouse=True)
    def setup(self, registry):
        self.registry = registry
        registry.register_table("PAT_ENC", [
            {"PAT_ENC_CSN_ID": 1001, "PAT_ID": "Z1"},
            {"PAT_ENC_CSN_ID": 1002, "PAT_ID": "Z1"},
            {"PAT_ENC_CSN_ID": 1003, "PAT_ID": "Z2"},
        ])

    def test_get_encounters_for_patient(self):
        csns = self.registry.get_encounters_for_patient("Z1")
        assert len(csns) == 2
        assert "1001" in csns
        assert "1002" in csns

    def test_get_encounters_for_unknown_patient_returns_empty(self):
        assert self.registry.get_encounters_for_patient("Z999") == []

    def test_get_patient_for_unknown_encounter_returns_none(self):
        assert self.registry.get_patient_for_encounter(99999) is None

    def test_get_encounter_for_unknown_har_returns_none(self):
        assert self.registry.get_encounter_for_har(99999) is None

    def test_get_encounter_for_unknown_note_returns_none(self):
        assert self.registry.get_encounter_for_note("UNKNOWN") is None

    def test_get_encounter_for_unknown_order_returns_none(self):
        assert self.registry.get_encounter_for_order("UNKNOWN") is None

    def test_get_encounter_for_unknown_fsd_returns_none(self):
        assert self.registry.get_encounter_for_fsd("UNKNOWN") is None

    def test_get_hospital_encounter_csns_empty_without_pat_enc_hsp(self):
        assert self.registry.get_hospital_encounter_csns() == []

    def test_get_hospital_encounter_csns_after_hsp_registration(self):
        self.registry.register_table("PAT_ENC_HSP", [
            {"PAT_ENC_CSN_ID": 1001, "HSP_ACCOUNT_ID": 5001, "PAT_ID": "Z1"},
        ])
        assert "1001" in self.registry.get_hospital_encounter_csns()
        assert "1002" not in self.registry.get_hospital_encounter_csns()

    def test_get_har_ids(self):
        self.registry.register_table("PAT_ENC_HSP", [
            {"PAT_ENC_CSN_ID": 1001, "HSP_ACCOUNT_ID": 5001, "PAT_ID": "Z1"},
            {"PAT_ENC_CSN_ID": 1003, "HSP_ACCOUNT_ID": 5002, "PAT_ID": "Z2"},
        ])
        har_ids = self.registry.get_har_ids()
        assert "5001" in har_ids
        assert "5002" in har_ids


# ── validate_foreign_keys ────────────────────────────────────────────────────

class TestValidateForeignKeys:
    @pytest.fixture(autouse=True)
    def setup(self, registry):
        self.registry = registry
        registry.register_ids("PATIENT", "PAT_ID", ["Z1", "Z2"])
        registry.register_ids("PAT_ENC", "PAT_ENC_CSN_ID", ["1001", "1002"])

    def test_passes_valid_fk_rows(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        rows = [{"PAT_ID": "Z1", "ALLERGY_ID": 1}, {"PAT_ID": "Z2", "ALLERGY_ID": 2}]
        result = self.registry.validate_foreign_keys("ALLERGY", rows, fks)
        assert len(result["valid"]) == 2
        assert len(result["invalid"]) == 0
        assert len(result["errors"]) == 0

    def test_rejects_invalid_fk_rows(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        rows = [{"PAT_ID": "Z1", "ALLERGY_ID": 1}, {"PAT_ID": "Z999", "ALLERGY_ID": 2}]
        result = self.registry.validate_foreign_keys("ALLERGY", rows, fks)
        assert len(result["valid"]) == 1
        assert len(result["invalid"]) == 1
        assert len(result["errors"]) == 1

    def test_error_message_contains_table_and_value(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        rows = [{"PAT_ID": "BADID"}]
        result = self.registry.validate_foreign_keys("ALLERGY", rows, fks)
        assert "ALLERGY" in result["errors"][0]
        assert "BADID" in result["errors"][0]
        assert "PATIENT" in result["errors"][0]

    def test_allows_null_fk_values(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        rows = [{"PAT_ID": None, "ALLERGY_ID": 1}]
        result = self.registry.validate_foreign_keys("ALLERGY", rows, fks)
        assert len(result["valid"]) == 1

    def test_allows_empty_string_fk_values(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        rows = [{"PAT_ID": "", "ALLERGY_ID": 1}]
        result = self.registry.validate_foreign_keys("ALLERGY", rows, fks)
        assert len(result["valid"]) == 1

    def test_empty_fk_list_passes_all_rows(self):
        rows = [{"PAT_ID": "ANYTHING"}, {"PAT_ID": "WHATEVER"}]
        result = self.registry.validate_foreign_keys("PATIENT", rows, [])
        assert len(result["valid"]) == 2
        assert len(result["errors"]) == 0

    def test_multiple_fks_all_must_pass(self):
        fks = [
            {"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}},
            {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC", "column": "PAT_ENC_CSN_ID"}},
        ]
        rows = [
            {"PAT_ID": "Z1", "PAT_ENC_CSN_ID": "1001"},   # valid
            {"PAT_ID": "Z1", "PAT_ENC_CSN_ID": "9999"},   # invalid CSN
            {"PAT_ID": "Z999", "PAT_ENC_CSN_ID": "1001"},  # invalid PAT
        ]
        result = self.registry.validate_foreign_keys("HNO_INFO", rows, fks)
        assert len(result["valid"]) == 1
        assert len(result["invalid"]) == 2

    def test_missing_fk_column_treated_as_null(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        rows = [{"ALLERGY_ID": 1}]  # no PAT_ID key at all
        result = self.registry.validate_foreign_keys("ALLERGY", rows, fks)
        # Missing key → row.get() returns None → treated as nullable FK → valid
        assert len(result["valid"]) == 1

    def test_empty_rows_returns_empty_result(self):
        fks = [{"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}}]
        result = self.registry.validate_foreign_keys("ALLERGY", [], fks)
        assert result == {"valid": [], "invalid": [], "errors": []}


# ── clear ─────────────────────────────────────────────────────────────────────

class TestClear:
    def test_resets_all_id_state(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1"])
        registry.clear()
        assert registry.get_ids("PATIENT", "PAT_ID") == []

    def test_resets_encounter_patient_map(self, registry):
        registry.register_table("PAT_ENC", [{"PAT_ENC_CSN_ID": 1001, "PAT_ID": "Z1"}])
        registry.clear()
        assert registry.get_patient_for_encounter(1001) is None

    def test_resets_har_map(self, registry):
        registry.register_table("PAT_ENC_HSP", [{"PAT_ENC_CSN_ID": 1001, "HSP_ACCOUNT_ID": 5001, "PAT_ID": "Z1"}])
        registry.clear()
        assert registry.get_encounter_for_har(5001) is None

    def test_can_register_after_clear(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1"])
        registry.clear()
        registry.register_ids("PATIENT", "PAT_ID", ["Z2"])
        assert registry.has_id("PATIENT", "PAT_ID", "Z2")
        assert not registry.has_id("PATIENT", "PAT_ID", "Z1")


# ── get_summary ───────────────────────────────────────────────────────────────

class TestGetSummary:
    def test_returns_id_counts(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1", "Z2"])
        registry.register_ids("PAT_ENC", "PAT_ENC_CSN_ID", [1, 2, 3])
        summary = registry.get_summary()
        assert summary["PATIENT"]["PAT_ID"] == 2
        assert summary["PAT_ENC"]["PAT_ENC_CSN_ID"] == 3

    def test_empty_registry_returns_empty_dict(self, registry):
        assert registry.get_summary() == {}

    def test_summary_reflects_deduplication(self, registry):
        registry.register_ids("PATIENT", "PAT_ID", ["Z1", "Z1", "Z2"])
        summary = registry.get_summary()
        assert summary["PATIENT"]["PAT_ID"] == 2
