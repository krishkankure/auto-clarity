import pytest

from clarity_synth.schema import (
    GENERATION_PHASES,
    TABLES,
    get_all_table_names,
    get_column_names,
    get_generation_order,
    get_schema,
)

ALL_TABLE_NAMES = [
    "PATIENT", "PATIENT_RACE", "PAT_ENC", "PAT_ENC_HSP",
    "HSP_ACCT_DX_LIST", "PROBLEM_LIST", "ALLERGY",
    "HNO_INFO", "HNO_NOTE_TEXT", "ORDER_PROC", "ORDER_RESULTS",
    "ORDER_MED", "IP_FLWSHT_REC", "IP_FLWSHT_MEAS",
    "IP_FLO_GP_DATA", "V_PAT_ADT_LOCATION_HX",
    "EDG_CURRENT_ICD10", "CLARITY_EAP",
]


class TestSchemaRegistry:
    def test_exports_all_18_tables(self):
        assert len(get_all_table_names()) == 18
        for name in ALL_TABLE_NAMES:
            assert name in TABLES

    def test_every_table_has_required_fields(self):
        for name in ALL_TABLE_NAMES:
            schema = TABLES[name]
            assert schema["name"] == name
            assert schema["purpose"]
            assert schema["grain"]
            assert len(schema["primary_key"]) > 0
            assert isinstance(schema["foreign_keys"], list)
            assert len(schema["columns"]) > 0
            assert schema["generation_hints"]

    def test_every_column_has_all_fields(self):
        for name in ALL_TABLE_NAMES:
            schema = TABLES[name]
            for col in schema["columns"]:
                assert col["name"]
                assert col["type"]
                assert isinstance(col["nullable"], bool)
                assert isinstance(col["key"], str)
                assert col["description"]

    def test_pk_columns_are_not_null(self):
        for name in ALL_TABLE_NAMES:
            schema = TABLES[name]
            for pk_col in schema["primary_key"]:
                col = next((c for c in schema["columns"] if c["name"] == pk_col), None)
                assert col is not None, f"{name}.{pk_col} not found in columns"
                assert col["nullable"] is False, f"{name}.{pk_col} should be NOT NULL"

    def test_fk_references_point_to_existing_tables(self):
        for name in ALL_TABLE_NAMES:
            schema = TABLES[name]
            for fk in schema["foreign_keys"]:
                ref_table = fk["references"]["table"]
                ref_col = fk["references"]["column"]
                assert ref_table in TABLES, f"{name}: FK references unknown table {ref_table}"
                parent_schema = TABLES[ref_table]
                parent_col = next((c for c in parent_schema["columns"] if c["name"] == ref_col), None)
                assert parent_col is not None, f"{name}: FK references unknown column {ref_table}.{ref_col}"

    def test_generation_order_includes_all_18_tables(self):
        order = get_generation_order()
        assert len(order) == 18
        for name in ALL_TABLE_NAMES:
            assert name in order

    def test_generation_phases_have_no_duplicate_tables(self):
        all_tables = [t for phase in GENERATION_PHASES for t in phase["tables"]]
        assert len(set(all_tables)) == len(all_tables)

    def test_get_column_names_returns_correct_names(self):
        cols = get_column_names("PATIENT")
        assert "PAT_ID" in cols
        assert "BIRTH_DATE" in cols
        assert "LAST_NAME" in cols

    def test_get_schema_raises_for_unknown_table(self):
        with pytest.raises(ValueError, match="Unknown table: FAKE_TABLE"):
            get_schema("FAKE_TABLE")

    def test_patient_is_in_phase_1(self):
        phase1 = next(p for p in GENERATION_PHASES if p["phase"] == 1)
        assert "PATIENT" in phase1["tables"]

    def test_child_tables_are_in_later_phases_than_parents(self):
        table_phase = {
            t: phase["phase"]
            for phase in GENERATION_PHASES
            for t in phase["tables"]
        }
        for name in ALL_TABLE_NAMES:
            schema = TABLES[name]
            for fk in schema["foreign_keys"]:
                ref_table = fk["references"]["table"]
                assert table_phase[name] > table_phase[ref_table], (
                    f"{name} (phase {table_phase[name]}) should be after "
                    f"{ref_table} (phase {table_phase[ref_table]})"
                )
