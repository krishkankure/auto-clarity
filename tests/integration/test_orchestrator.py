"""
Integration tests for the Orchestrator.

All Generator API calls are mocked — no real Anthropic requests are made.
Tests verify coordination: FK registration, PSV writing, DataRegistry ingestion,
batch mode, include_notes flag, manifest structure, and extra_context routing.
"""
import json
import os
from unittest.mock import MagicMock, call, patch

import pytest

from clarity_synth.context_builder import HOSPITAL_ENC_TYPES
from clarity_synth.orchestrator import BATCH_SIZE, Orchestrator


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_output(tmp_path):
    return str(tmp_path / "clarity_output")


@pytest.fixture
def base_config(tmp_output):
    return {
        "prompt": "3 cardiology patients",
        "patients": 3,
        "encounters_per_patient": 2,
        "output": tmp_output,
        "model": "claude-sonnet-4-20250514",
        "api_key": "sk-ant-test",
        "include_notes": False,
        "seed": None,
        "verbose": False,
    }


# ── Row factories ─────────────────────────────────────────────────────────────

def _make_patient_rows(n=3):
    return [
        {
            "PAT_ID": f"Z{i}", "PAT_MRN_ID": f"MRN{i}", "BIRTH_DATE": "1970-01-01",
            "DEATH_DATE": None, "SEX_C": 1, "FIRST_NAME": f"First{i}",
            "LAST_NAME": f"Last{i}", "LANGUAGE_C": None, "MARITAL_STATUS_C": None,
            "ZIP": None, "STATE": None, "CITY": None, "ADDRESS_LINE1": None,
        }
        for i in range(1, n + 1)
    ]


def _make_enc_rows(pat_ids, enc_type=1):
    rows = []
    csn = 100001
    for pid in pat_ids:
        for _ in range(2):
            rows.append({
                "PAT_ENC_CSN_ID": csn, "PAT_ID": pid,
                "PAT_ENC_DATE_REAL": 67000.0, "CONTACT_DATE": "2024-01-01",
                "CONTACT_TIME": None, "ENC_TYPE_C": enc_type,
                "ENC_TYPE_TITLE": "Outpatient" if enc_type == 1 else "Inpatient",
                "APPT_STATUS_C": None, "DEPARTMENT_ID": None, "PRIMARY_LOC_ID": None,
                "SERV_AREA_ID": None, "COVERAGE_ID": None, "INPATIENT_DATA_ID": None,
                "VISIT_PROV_ID": None, "AGE": None,
            })
            csn += 1
    return rows


def _make_hsp_rows(csns):
    return [
        {
            "PAT_ENC_CSN_ID": csn, "PAT_ID": "Z1",
            "HSP_ACCOUNT_ID": 500000 + i, "ADT_SERV_AREA_ID": None,
            "DEPARTMENT_ID": None, "HOSP_ADMSN_TIME": "2024-01-01 08:00",
            "HOSP_DISCH_TIME": "2024-01-03 14:00", "MU_HOSP_ADMSN_TIME": None,
            "PAT_CLASS_C": 1,
        }
        for i, csn in enumerate(csns)
    ]


# ── Basic run ─────────────────────────────────────────────────────────────────

class TestOrchestratorRun:
    def test_creates_output_directory(self, base_config, tmp_output):
        assert not os.path.exists(tmp_output)
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()
        assert os.path.exists(tmp_output)

    def test_writes_manifest_json(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()

        manifest_path = os.path.join(tmp_output, "_manifest.json")
        assert os.path.exists(manifest_path)
        with open(manifest_path) as f:
            manifest = json.load(f)

        assert manifest["prompt"] == base_config["prompt"]
        assert manifest["patient_count"] == base_config["patients"]
        assert "tables" in manifest
        assert "api_usage" in manifest

    def test_manifest_has_full_structure(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()

        with open(os.path.join(tmp_output, "_manifest.json")) as f:
            manifest = json.load(f)

        assert "generated_at" in manifest
        assert "clarity_synth_version" in manifest
        assert "model" in manifest
        assert "seed" in manifest
        assert "summary" in manifest
        assert "warnings" in manifest
        assert "errors" in manifest
        assert "api_usage" in manifest
        assert "api_calls" in manifest["api_usage"]
        assert "total_tokens" in manifest["api_usage"]

    def test_writes_psv_files_for_each_table(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()
        assert os.path.exists(os.path.join(tmp_output, "PATIENT.psv"))
        assert os.path.exists(os.path.join(tmp_output, "PAT_ENC.psv"))

    def test_registers_patient_ids_for_child_tables(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(3)
        enc_rows = _make_enc_rows(["Z1", "Z2", "Z3"])

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return enc_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert orch.table_results["PATIENT"]["rows"] == 3
        assert orch.table_results["PAT_ENC"]["rows"] == 6

    def test_fk_violations_go_to_warnings_not_errors(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(1)
        bad_enc_rows = [
            {
                "PAT_ENC_CSN_ID": 999, "PAT_ID": "DOES_NOT_EXIST",
                "PAT_ENC_DATE_REAL": 67000.0, "CONTACT_DATE": "2024-01-01",
                "CONTACT_TIME": None, "ENC_TYPE_C": 1, "ENC_TYPE_TITLE": "Outpatient",
                "APPT_STATUS_C": None, "DEPARTMENT_ID": None, "PRIMARY_LOC_ID": None,
                "SERV_AREA_ID": None, "COVERAGE_ID": None, "INPATIENT_DATA_ID": None,
                "VISIT_PROV_ID": None, "AGE": None,
            }
        ]

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return bad_enc_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert len(orch.warnings) > 0
        assert orch.table_results["PAT_ENC"]["rows"] == 0
        assert orch.table_results["PAT_ENC"]["invalid_rows"] == 1

    def test_generator_exception_recorded_as_error(self, base_config, tmp_output):
        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                raise RuntimeError("API exploded")
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert len(orch.errors) > 0
        assert "PATIENT" in orch.errors[0]

    def test_run_returns_summary_dict(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        result = orch.run()

        assert "tables_generated" in result
        assert "total_rows" in result
        assert "api_calls" in result
        assert "warnings" in result
        assert isinstance(result["tables_generated"], int)
        assert isinstance(result["total_rows"], int)


# ── include_notes flag ────────────────────────────────────────────────────────

class TestIncludeNotesFlag:
    def test_hno_note_text_skipped_when_include_notes_false(self, base_config, tmp_output):
        base_config["include_notes"] = False
        called_tables = []

        def side_effect(table_name, prompt):
            called_tables.append(table_name)
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert "HNO_NOTE_TEXT" not in called_tables

    def test_hno_note_text_generated_when_include_notes_true(self, base_config, tmp_output):
        base_config["include_notes"] = True
        called_tables = []

        def side_effect(table_name, prompt):
            called_tables.append(table_name)
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert "HNO_NOTE_TEXT" in called_tables


# ── Seed ─────────────────────────────────────────────────────────────────────

class TestSeed:
    def test_seed_in_config_does_not_crash(self, base_config, tmp_output):
        base_config["seed"] = 42
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()  # should not raise

    def test_seed_none_does_not_crash(self, base_config, tmp_output):
        base_config["seed"] = None
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()


# ── DataRegistry integration ─────────────────────────────────────────────────

class TestDataRegistryIntegration:
    def test_data_registry_populated_after_patient_generation(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(3)

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()
        # DataRegistry doesn't ingest PATIENT directly, but IdRegistry should have PAT_IDs
        assert orch.id_registry.has_id("PATIENT", "PAT_ID", "Z1")

    def test_data_registry_populated_after_pat_enc_generation(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(3)
        enc_rows = _make_enc_rows(["Z1", "Z2", "Z3"], enc_type=2)  # inpatient

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return enc_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        # DataRegistry should have classified hospital encounters
        hosp_csns = orch.data_registry.get_hospital_csns()
        assert len(hosp_csns) == 6  # all 6 encounters are inpatient (ENC_TYPE_C=2)

    def test_outpatient_encounters_not_in_hospital_csns(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(2)
        enc_rows = _make_enc_rows(["Z1", "Z2"], enc_type=1)  # ambulatory

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return enc_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert orch.data_registry.get_hospital_csns() == []


# ── Hospital encounter routing ────────────────────────────────────────────────

class TestHospitalEncounterRouting:
    def test_hospital_csn_constraint_injected_into_pat_enc_hsp_prompt(
        self, base_config, tmp_output
    ):
        """Verify the prompt for PAT_ENC_HSP contains the hospital CSN constraint."""
        base_config["include_notes"] = False
        patient_rows = _make_patient_rows(2)
        enc_rows = _make_enc_rows(["Z1", "Z2"], enc_type=2)  # inpatient → hospital
        captured_prompts = {}

        def side_effect(table_name, prompt):
            captured_prompts[table_name] = prompt
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return enc_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert "PAT_ENC_HSP" in captured_prompts
        assert "CRITICAL" in captured_prompts["PAT_ENC_HSP"]

    def test_no_hospital_constraint_when_all_outpatient(
        self, base_config, tmp_output
    ):
        """If all encounters are outpatient, hospital constraint should be empty."""
        base_config["include_notes"] = False
        patient_rows = _make_patient_rows(2)
        enc_rows = _make_enc_rows(["Z1", "Z2"], enc_type=1)  # ambulatory
        captured_prompts = {}

        def side_effect(table_name, prompt):
            captured_prompts[table_name] = prompt
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return enc_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        # PAT_ENC_HSP prompt should not contain CRITICAL hospital warning
        if "PAT_ENC_HSP" in captured_prompts:
            assert "CRITICAL" not in captured_prompts["PAT_ENC_HSP"]


# ── _build_extra_context ──────────────────────────────────────────────────────

class TestBuildExtraContext:
    """Test the extra context routing logic directly."""

    def _setup_orch(self, base_config):
        orch = Orchestrator(base_config)
        return orch

    def test_hospital_tables_get_hospital_constraint(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        # Seed the DataRegistry with hospital encounters
        from clarity_synth.context_builder import DataRegistry
        orch.data_registry._encounter_meta = {
            "1001": {"pat_id": "Z1", "contact_date": "2024-01-01", "is_hospital": True, "admit": None, "disch": None},
            "1002": {"pat_id": "Z2", "contact_date": "2024-01-01", "is_hospital": False, "admit": None, "disch": None},
        }
        for table in ("PAT_ENC_HSP", "IP_FLWSHT_REC", "V_PAT_ADT_LOCATION_HX"):
            ctx = orch._build_extra_context(table)
            assert ctx is not None
            # Should have hospital constraint key
            assert any("hospital" in k.lower() or "Hospital" in k for k in ctx)

    def test_order_proc_gets_encounter_windows(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        orch.data_registry._encounter_meta = {
            "1001": {"pat_id": "Z1", "contact_date": "2024-01-01", "is_hospital": False, "admit": None, "disch": None},
        }
        ctx = orch._build_extra_context("ORDER_PROC")
        assert ctx is not None
        assert any("encounter" in k.lower() or "Encounter" in k for k in ctx)

    def test_problem_list_gets_icd10_reference(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        orch.data_registry._icd10_codes = [
            {"DX_ID": "1", "DX_CODE": "I50.9", "DX_NAME": "Heart failure"}
        ]
        ctx = orch._build_extra_context("PROBLEM_LIST")
        assert ctx is not None
        assert any("ICD" in k or "icd" in k.lower() for k in ctx)

    def test_order_proc_gets_procedure_reference(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        orch.data_registry._procedures = [
            {"PROC_ID": "201", "PROC_CODE": "93000", "PROC_NAME": "ECG"}
        ]
        ctx = orch._build_extra_context("ORDER_PROC")
        assert ctx is not None
        assert any("procedure" in k.lower() or "CLARITY_EAP" in k for k in ctx)

    def test_hno_note_text_gets_meds_and_problems(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        orch.data_registry._meds_by_csn = {
            "1001": [{"MED_NAME": "Lisinopril", "DOSE": "10", "DOSE_UNIT": "mg"}]
        }
        orch.data_registry._problems_by_pat = {
            "Z1": [{"PROBLEM_NAME": "Hypertension", "STATUS_C": 1}]
        }
        ctx = orch._build_extra_context("HNO_NOTE_TEXT")
        assert ctx is not None
        # Should have both meds and problems context
        combined = " ".join(ctx.keys()) + " " + " ".join(ctx.values())
        assert "Lisinopril" in combined or "Medications" in combined
        assert "Hypertension" in combined or "problems" in combined.lower()

    def test_order_results_gets_order_timestamps(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        orch.data_registry._orders_by_id = {
            "O001": {"ORDER_ID": "O001", "PAT_ENC_CSN_ID": "1001",
                     "ORDER_TIME": "2024-01-01 09:00", "PROC_NAME": "CBC"}
        }
        ctx = orch._build_extra_context("ORDER_RESULTS")
        assert ctx is not None
        combined = " ".join(ctx.values())
        assert "O001" in combined or "ORDER" in combined

    def test_patient_table_has_no_extra_context(self, base_config, tmp_output):
        orch = self._setup_orch(base_config)
        ctx = orch._build_extra_context("PATIENT")
        assert ctx is None or ctx == {}


# ── Batch mode ────────────────────────────────────────────────────────────────

class TestBatchMode:
    def test_batch_mode_triggered_for_patients_above_batch_size(
        self, base_config, tmp_output
    ):
        base_config["patients"] = BATCH_SIZE + 1  # 21
        base_config["include_notes"] = False

        call_counts: dict[str, int] = {}

        def side_effect(table_name, prompt):
            call_counts[table_name] = call_counts.get(table_name, 0) + 1
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        # PATIENT should be called twice (once per batch)
        assert call_counts.get("PATIENT", 0) == 2

    def test_psv_files_have_single_header_in_batch_mode(
        self, base_config, tmp_output
    ):
        base_config["patients"] = BATCH_SIZE + 1  # 21
        base_config["include_notes"] = False

        patient_rows_batch1 = _make_patient_rows(BATCH_SIZE)
        patient_rows_batch2 = [
            {
                "PAT_ID": f"Z{BATCH_SIZE + 1}", "PAT_MRN_ID": f"MRN{BATCH_SIZE + 1}",
                "BIRTH_DATE": "1990-01-01", "DEATH_DATE": None, "SEX_C": 1,
                "FIRST_NAME": "Extra", "LAST_NAME": "Patient", "LANGUAGE_C": None,
                "MARITAL_STATUS_C": None, "ZIP": None, "STATE": None,
                "CITY": None, "ADDRESS_LINE1": None,
            }
        ]
        batch_counter = {"n": 0}

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                batch_counter["n"] += 1
                return patient_rows_batch1 if batch_counter["n"] == 1 else patient_rows_batch2
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        psv_path = os.path.join(tmp_output, "PATIENT.psv")
        assert os.path.exists(psv_path)
        with open(psv_path, encoding="utf-8") as f:
            content = f.read()
        lines = content.strip().split("\n")
        header_lines = [l for l in lines if l.startswith("PAT_ID")]
        assert len(header_lines) == 1  # exactly one header

    def test_id_registry_persists_across_batches(self, base_config, tmp_output):
        base_config["patients"] = BATCH_SIZE + 1  # 21
        base_config["include_notes"] = False

        patient_rows_b1 = _make_patient_rows(BATCH_SIZE)
        patient_rows_b2 = [
            {
                "PAT_ID": "ZExtra", "PAT_MRN_ID": "MRNExtra",
                "BIRTH_DATE": "1990-01-01", "DEATH_DATE": None, "SEX_C": 1,
                "FIRST_NAME": "Extra", "LAST_NAME": "Patient", "LANGUAGE_C": None,
                "MARITAL_STATUS_C": None, "ZIP": None, "STATE": None,
                "CITY": None, "ADDRESS_LINE1": None,
            }
        ]
        batch_counter = {"n": 0}

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                batch_counter["n"] += 1
                return patient_rows_b1 if batch_counter["n"] == 1 else patient_rows_b2
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        # Both batches' patient IDs should be in the registry
        all_pats = orch.id_registry.get_ids("PATIENT", "PAT_ID")
        assert "Z1" in all_pats       # from batch 1
        assert "ZExtra" in all_pats   # from batch 2

    def test_data_registry_cleared_between_batches(self, base_config, tmp_output):
        """DataRegistry should only reflect the current batch, not carry over state."""
        base_config["patients"] = BATCH_SIZE + 1  # 21
        base_config["include_notes"] = False

        # We'll capture the data_registry state after each PATIENT call
        states_after_patient = []

        original_generate = None

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                # DataRegistry should be empty (just cleared for this batch)
                states_after_patient.append(
                    len(orch.data_registry._encounter_meta)
                )
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        # Both times PATIENT is called, data_registry should have been cleared
        assert len(states_after_patient) == 2
        # Both should be 0 (cleared before each batch's PATIENT call)
        assert states_after_patient[0] == 0
        assert states_after_patient[1] == 0


# ── PSV content correctness ───────────────────────────────────────────────────

class TestPsvContent:
    def test_patient_psv_has_correct_header(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()

        with open(os.path.join(tmp_output, "PATIENT.psv"), encoding="utf-8") as f:
            header = f.readline().strip()
        assert header.startswith("PAT_ID|PAT_MRN_ID|BIRTH_DATE")

    def test_patient_psv_contains_generated_data(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(2)

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        with open(os.path.join(tmp_output, "PATIENT.psv"), encoding="utf-8") as f:
            content = f.read()
        assert "Z1" in content
        assert "Z2" in content

    def test_invalid_rows_not_written_to_psv(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(1)
        bad_enc = [
            {
                "PAT_ENC_CSN_ID": 9999, "PAT_ID": "INVALID_ID",
                "PAT_ENC_DATE_REAL": 67000.0, "CONTACT_DATE": "2024-01-01",
                "CONTACT_TIME": None, "ENC_TYPE_C": 1, "ENC_TYPE_TITLE": "Outpatient",
                "APPT_STATUS_C": None, "DEPARTMENT_ID": None, "PRIMARY_LOC_ID": None,
                "SERV_AREA_ID": None, "COVERAGE_ID": None, "INPATIENT_DATA_ID": None,
                "VISIT_PROV_ID": None, "AGE": None,
            }
        ]

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            if table_name == "PAT_ENC":
                return bad_enc
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        with open(os.path.join(tmp_output, "PAT_ENC.psv"), encoding="utf-8") as f:
            content = f.read()
        # Only header — the bad row should not be written
        assert "INVALID_ID" not in content

    def test_all_psv_files_have_headers(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()

        for fname in os.listdir(tmp_output):
            if fname.endswith(".psv"):
                with open(os.path.join(tmp_output, fname), encoding="utf-8") as f:
                    first_line = f.readline().strip()
                assert "|" in first_line, f"{fname} header missing pipe delimiter"
                assert len(first_line) > 0, f"{fname} has empty header"


# ── table_results ─────────────────────────────────────────────────────────────

class TestTableResults:
    def test_table_results_keys_present(self, base_config, tmp_output):
        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(return_value=[])
        orch.run()

        for result in orch.table_results.values():
            assert "rows" in result
            assert "file" in result
            assert result["file"].endswith(".psv")

    def test_table_results_row_count_correct(self, base_config, tmp_output):
        patient_rows = _make_patient_rows(3)

        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                return patient_rows
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert orch.table_results["PATIENT"]["rows"] == 3

    def test_generator_error_stored_in_table_results(self, base_config, tmp_output):
        def side_effect(table_name, prompt):
            if table_name == "PATIENT":
                raise RuntimeError("Network error")
            return []

        orch = Orchestrator(base_config)
        orch.generator.generate_table_data = MagicMock(side_effect=side_effect)
        orch.run()

        assert "error" in orch.table_results["PATIENT"]
        assert orch.table_results["PATIENT"]["rows"] == 0
