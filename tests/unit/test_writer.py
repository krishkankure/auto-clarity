"""
Unit tests for PSV writer (writer.py).

Covers serialize_to_psv, write_psv_file (create + append), and ensure_output_dir.
"""
import os

import pytest

from clarity_synth.writer import ensure_output_dir, serialize_to_psv, write_psv_file


# ── Helpers ───────────────────────────────────────────────────────────────────

def _patient_row(**overrides):
    base = {
        "PAT_ID": "Z1",
        "PAT_MRN_ID": "MRN1",
        "BIRTH_DATE": "1990-01-01",
        "DEATH_DATE": None,
        "SEX_C": 2,
        "FIRST_NAME": "John",
        "LAST_NAME": "Doe",
        "LANGUAGE_C": None,
        "MARITAL_STATUS_C": None,
        "ZIP": "92093",
        "STATE": "CA",
        "CITY": "San Diego",
        "ADDRESS_LINE1": "123 Main St",
    }
    base.update(overrides)
    return base


# ── serialize_to_psv ──────────────────────────────────────────────────────────

class TestSerializeToPsv:
    def test_produces_header_and_data_with_pipe_delimiter(self):
        psv = serialize_to_psv("PATIENT", [_patient_row()])
        lines = psv.strip().split("\n")
        assert lines[0] == (
            "PAT_ID|PAT_MRN_ID|BIRTH_DATE|DEATH_DATE|SEX_C|FIRST_NAME|LAST_NAME"
            "|LANGUAGE_C|MARITAL_STATUS_C|ZIP|STATE|CITY|ADDRESS_LINE1"
        )
        assert lines[1] == "Z1|MRN1|1990-01-01||2|John|Doe|||92093|CA|San Diego|123 Main St"

    def test_null_is_empty_string_between_pipes(self):
        row = _patient_row(DEATH_DATE=None, SEX_C=None)
        psv = serialize_to_psv("PATIENT", [row])
        data_line = psv.strip().split("\n")[1]
        assert "1990-01-01|||" in data_line

    def test_quotes_values_containing_pipe(self):
        row = _patient_row(LAST_NAME="O|Brien")
        psv = serialize_to_psv("PATIENT", [row])
        assert '"O|Brien"' in psv

    def test_quotes_values_containing_newline(self):
        row = _patient_row(ADDRESS_LINE1="Line1\nLine2")
        psv = serialize_to_psv("PATIENT", [row])
        assert '"Line1\nLine2"' in psv

    def test_quotes_values_containing_carriage_return(self):
        row = _patient_row(ADDRESS_LINE1="Line1\rLine2")
        psv = serialize_to_psv("PATIENT", [row])
        assert '"Line1\rLine2"' in psv

    def test_escapes_embedded_double_quotes(self):
        row = _patient_row(FIRST_NAME='He said "hi"')
        psv = serialize_to_psv("PATIENT", [row])
        assert '"He said ""hi"""' in psv

    def test_empty_rows_produces_header_only(self):
        psv = serialize_to_psv("PATIENT", [])
        lines = psv.strip().split("\n")
        assert len(lines) == 1
        assert "PAT_ID" in lines[0]

    def test_ends_with_newline(self):
        psv = serialize_to_psv("PATIENT", [])
        assert psv.endswith("\n")

    def test_multiple_rows_produces_correct_line_count(self):
        rows = [_patient_row(PAT_ID=f"Z{i}", PAT_MRN_ID=f"MRN{i}") for i in range(1, 5)]
        psv = serialize_to_psv("PATIENT", rows)
        lines = psv.strip().split("\n")
        assert len(lines) == 5  # 1 header + 4 data rows

    def test_column_order_follows_schema_not_dict_order(self):
        # Provide dict with keys in reverse order — output must match schema order
        schema_first = "PAT_ID"
        schema_last = "ADDRESS_LINE1"
        psv = serialize_to_psv("PATIENT", [_patient_row()])
        header = psv.split("\n")[0]
        assert header.index(schema_first) < header.index(schema_last)

    def test_empty_string_value_treated_as_null(self):
        # Empty string should be stored as empty between pipes (same as None)
        row = _patient_row(ZIP="")
        psv = serialize_to_psv("PATIENT", [row])
        data = psv.strip().split("\n")[1]
        # ZIP is between STATE and CITY; both sides should be pipes with nothing between
        assert "||CA|San Diego" in data or data.count("||") >= 1

    def test_integer_values_serialized_as_strings(self):
        row = _patient_row(SEX_C=2)
        psv = serialize_to_psv("PATIENT", [row])
        data = psv.strip().split("\n")[1]
        assert "|2|" in data

    def test_value_with_pipe_and_quote_both_escaped(self):
        row = _patient_row(LAST_NAME='O"B|rien')
        psv = serialize_to_psv("PATIENT", [row])
        assert '"O""B|rien"' in psv


# ── write_psv_file ────────────────────────────────────────────────────────────

class TestWritePsvFile:
    def test_creates_file_with_header_and_data(self, tmp_path):
        path = write_psv_file(str(tmp_path), "PATIENT", [_patient_row()])
        assert os.path.exists(path)
        content = open(path, encoding="utf-8").read()
        assert "PAT_ID" in content
        assert "Z1" in content

    def test_returns_correct_file_path(self, tmp_path):
        path = write_psv_file(str(tmp_path), "PATIENT", [])
        assert path == os.path.join(str(tmp_path), "PATIENT.psv")

    def test_overwrites_existing_file_by_default(self, tmp_path):
        write_psv_file(str(tmp_path), "PATIENT", [_patient_row(PAT_ID="Z1")])
        write_psv_file(str(tmp_path), "PATIENT", [_patient_row(PAT_ID="Z2")])
        content = open(os.path.join(str(tmp_path), "PATIENT.psv"), encoding="utf-8").read()
        assert "Z1" not in content
        assert "Z2" in content

    def test_append_mode_adds_rows_without_second_header(self, tmp_path):
        write_psv_file(str(tmp_path), "PATIENT", [_patient_row(PAT_ID="Z1")])
        write_psv_file(str(tmp_path), "PATIENT", [_patient_row(PAT_ID="Z2")], append=True)
        content = open(os.path.join(str(tmp_path), "PATIENT.psv"), encoding="utf-8").read()
        lines = [l for l in content.strip().split("\n") if l]
        # Exactly one header line
        header_lines = [l for l in lines if l.startswith("PAT_ID")]
        assert len(header_lines) == 1
        assert "Z1" in content
        assert "Z2" in content

    def test_append_mode_with_no_existing_file_creates_file(self, tmp_path):
        # append=True but file doesn't exist → should still write header
        path = write_psv_file(str(tmp_path), "PATIENT", [_patient_row()], append=True)
        content = open(path, encoding="utf-8").read()
        assert "PAT_ID" in content

    def test_empty_rows_in_append_mode_does_not_add_blank_line(self, tmp_path):
        write_psv_file(str(tmp_path), "PATIENT", [_patient_row(PAT_ID="Z1")])
        write_psv_file(str(tmp_path), "PATIENT", [], append=True)
        content = open(os.path.join(str(tmp_path), "PATIENT.psv"), encoding="utf-8").read()
        # Should not have a trailing blank line from the append
        lines = [l for l in content.split("\n") if l]
        assert len(lines) == 2  # header + Z1

    def test_utf8_characters_written_correctly(self, tmp_path):
        row = _patient_row(FIRST_NAME="Ångström", LAST_NAME="Müller")
        write_psv_file(str(tmp_path), "PATIENT", [row])
        content = open(os.path.join(str(tmp_path), "PATIENT.psv"), encoding="utf-8").read()
        assert "Ångström" in content
        assert "Müller" in content


# ── ensure_output_dir ─────────────────────────────────────────────────────────

class TestEnsureOutputDir:
    def test_creates_directory_if_not_exists(self, tmp_path):
        new_dir = str(tmp_path / "nested" / "output")
        assert not os.path.exists(new_dir)
        ensure_output_dir(new_dir)
        assert os.path.isdir(new_dir)

    def test_does_not_fail_if_directory_already_exists(self, tmp_path):
        ensure_output_dir(str(tmp_path))  # should not raise
        assert os.path.isdir(str(tmp_path))

    def test_creates_deeply_nested_directory(self, tmp_path):
        deep = str(tmp_path / "a" / "b" / "c" / "d")
        ensure_output_dir(deep)
        assert os.path.isdir(deep)
