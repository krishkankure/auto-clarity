"""
ID Registry — in-memory tracker for generated primary keys.

Enforces referential integrity at generation time by:
  1. Registering every PK produced by a table generation call.
  2. Providing FK lookup so child-table prompts include only valid parent IDs.
  3. Validating that generated child rows reference existing parent IDs.

Also maintains relationship maps (encounter→patient, HAR→encounter)
so child tables can derive consistent PAT_ID from a CSN reference.
"""
from __future__ import annotations


class IdRegistry:
    def __init__(self) -> None:
        # tableName → columnName → set of string values
        self._ids: dict[str, dict[str, set[str]]] = {}

        # PAT_ENC_CSN_ID → PAT_ID
        self._encounter_to_patient: dict[str, str] = {}
        # HSP_ACCOUNT_ID → PAT_ENC_CSN_ID
        self._har_to_encounter: dict[str, str] = {}
        # NOTE_ID → PAT_ENC_CSN_ID
        self._note_to_encounter: dict[str, str] = {}
        # ORDER_ID → PAT_ENC_CSN_ID
        self._order_to_encounter: dict[str, str] = {}
        # FSD_ID → PAT_ENC_CSN_ID
        self._fsd_to_encounter: dict[str, str] = {}

    # ── Registration ─────────────────────────────────────────────────────────

    def register_ids(self, table_name: str, column_name: str, values: list) -> None:
        """Register a set of generated ID values for a table column."""
        table_map = self._ids.setdefault(table_name, {})
        id_set = table_map.setdefault(column_name, set())
        for v in values:
            id_set.add(str(v))

    def register_table(self, table_name: str, rows: list[dict]) -> None:
        """
        Register generated rows for a table, extracting PKs and relationship maps.
        """
        if not rows:
            return

        # Register all column values for FK lookups
        for col in rows[0].keys():
            values = [r[col] for r in rows if r.get(col) not in (None, "")]
            if values:
                self.register_ids(table_name, col, values)

        # Build relationship maps
        if table_name == "PAT_ENC":
            for row in rows:
                if row.get("PAT_ENC_CSN_ID") and row.get("PAT_ID"):
                    self._encounter_to_patient[str(row["PAT_ENC_CSN_ID"])] = str(row["PAT_ID"])

        elif table_name == "PAT_ENC_HSP":
            for row in rows:
                if row.get("HSP_ACCOUNT_ID") and row.get("PAT_ENC_CSN_ID"):
                    self._har_to_encounter[str(row["HSP_ACCOUNT_ID"])] = str(row["PAT_ENC_CSN_ID"])

        elif table_name == "HNO_INFO":
            for row in rows:
                if row.get("NOTE_ID") and row.get("PAT_ENC_CSN_ID"):
                    self._note_to_encounter[str(row["NOTE_ID"])] = str(row["PAT_ENC_CSN_ID"])

        elif table_name == "ORDER_PROC":
            for row in rows:
                if row.get("ORDER_ID") and row.get("PAT_ENC_CSN_ID"):
                    self._order_to_encounter[str(row["ORDER_ID"])] = str(row["PAT_ENC_CSN_ID"])

        elif table_name == "IP_FLWSHT_REC":
            for row in rows:
                if row.get("FSD_ID") and row.get("PAT_ENC_CSN_ID"):
                    self._fsd_to_encounter[str(row["FSD_ID"])] = str(row["PAT_ENC_CSN_ID"])

    # ── Lookups ───────────────────────────────────────────────────────────────

    def get_ids(self, table_name: str, column_name: str) -> list[str]:
        """Get all registered IDs for a table column."""
        return list(self._ids.get(table_name, {}).get(column_name, set()))

    def has_id(self, table_name: str, column_name: str, value) -> bool:
        """Check if a specific ID value exists for a table column."""
        return str(value) in self._ids.get(table_name, {}).get(column_name, set())

    # ── Relationship lookups ──────────────────────────────────────────────────

    def get_patient_for_encounter(self, csn_id) -> str | None:
        return self._encounter_to_patient.get(str(csn_id))

    def get_encounter_for_har(self, har_id) -> str | None:
        return self._har_to_encounter.get(str(har_id))

    def get_encounter_for_note(self, note_id) -> str | None:
        return self._note_to_encounter.get(str(note_id))

    def get_encounter_for_order(self, order_id) -> str | None:
        return self._order_to_encounter.get(str(order_id))

    def get_encounter_for_fsd(self, fsd_id) -> str | None:
        return self._fsd_to_encounter.get(str(fsd_id))

    def get_encounters_for_patient(self, pat_id: str) -> list[str]:
        """Get all encounter CSNs that belong to a specific patient."""
        return [csn for csn, pid in self._encounter_to_patient.items() if pid == str(pat_id)]

    def get_hospital_encounter_csns(self) -> list[str]:
        """Get all hospital-encounter CSNs (those with PAT_ENC_HSP rows)."""
        return self.get_ids("PAT_ENC_HSP", "PAT_ENC_CSN_ID")

    def get_har_ids(self) -> list[str]:
        """Get all HSP_ACCOUNT_IDs."""
        return self.get_ids("PAT_ENC_HSP", "HSP_ACCOUNT_ID")

    # ── Validation ────────────────────────────────────────────────────────────

    def validate_foreign_keys(
        self, table_name: str, rows: list[dict], foreign_keys: list[dict]
    ) -> dict:
        """
        Validate that all FK values in rows exist in the parent table.

        Returns {"valid": [...], "invalid": [...], "errors": [...]}.
        """
        valid = []
        invalid = []
        errors = []

        for row in rows:
            row_valid = True
            for fk in foreign_keys:
                value = row.get(fk["column"])
                if value is None or value == "":
                    continue  # NULL FKs are allowed if nullable
                ref = fk["references"]
                if not self.has_id(ref["table"], ref["column"], value):
                    row_valid = False
                    errors.append(
                        f"{table_name}.{fk['column']}={value} references missing "
                        f"{ref['table']}.{ref['column']}"
                    )
            (valid if row_valid else invalid).append(row)

        return {"valid": valid, "invalid": invalid, "errors": errors}

    # ── Utility ───────────────────────────────────────────────────────────────

    def get_summary(self) -> dict:
        """Return ID counts per table and column."""
        return {
            table: {col: len(id_set) for col, id_set in col_map.items()}
            for table, col_map in self._ids.items()
        }

    def clear(self) -> None:
        """Reset all state (useful for testing)."""
        self._ids.clear()
        self._encounter_to_patient.clear()
        self._har_to_encounter.clear()
        self._note_to_encounter.clear()
        self._order_to_encounter.clear()
        self._fsd_to_encounter.clear()
