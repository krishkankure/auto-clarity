"""
Context Builder — cross-table semantic context for prompt injection.

The DataRegistry ingests successfully-generated rows from key tables so
the Orchestrator can build rich extra_context dicts for downstream tables.
This is the primary mechanism for enforcing logical consistency:

  - Hospital encounter filtering (IP_FLWSHT_REC, V_PAT_ADT_LOCATION_HX, PAT_ENC_HSP
    must only reference CSNs with ENC_TYPE_C in {2, 3, 4})
  - ICD-10 cross-referencing (PROBLEM_LIST/HSP_ACCT_DX_LIST must use
    DX_IDs from EDG_CURRENT_ICD10)
  - Procedure cross-referencing (ORDER_PROC PROC_IDs must come from CLARITY_EAP)
  - Temporal coherence (order/note timestamps must fall inside encounter windows)
  - Narrative consistency (HNO_NOTE_TEXT references actual meds and diagnoses)
"""
from __future__ import annotations

# ENC_TYPE_C values that indicate a hospital-level encounter.
# These are the standard Epic Clarity categories for encounters that generate
# PAT_ENC_HSP rows, flowsheets, and ADT history.
HOSPITAL_ENC_TYPES: frozenset[int] = frozenset({2, 3, 4})


class DataRegistry:
    """Stores generated row data for cross-table consistency context."""

    def __init__(self) -> None:
        # csn → {"pat_id", "contact_date", "is_hospital", "admit", "disch"}
        self._encounter_meta: dict[str, dict] = {}
        # csn → list of ORDER_MED dicts
        self._meds_by_csn: dict[str, list[dict]] = {}
        # order_id → ORDER_PROC dict
        self._orders_by_id: dict[str, dict] = {}
        # pat_id → list of PROBLEM_LIST dicts
        self._problems_by_pat: dict[str, list[dict]] = {}
        # Full EDG_CURRENT_ICD10 rows
        self._icd10_codes: list[dict] = []
        # Full CLARITY_EAP rows
        self._procedures: list[dict] = []

    # ── Ingestion ────────────────────────────────────────────────────────────

    def ingest(self, table_name: str, rows: list[dict]) -> None:
        """Register rows from a successfully-generated table."""
        if not rows:
            return
        handler = getattr(self, f"_ingest_{table_name.lower()}", None)
        if handler:
            handler(rows)

    def _ingest_pat_enc(self, rows: list[dict]) -> None:
        for r in rows:
            csn = str(r["PAT_ENC_CSN_ID"])
            enc_type = r.get("ENC_TYPE_C")
            self._encounter_meta[csn] = {
                "pat_id": str(r.get("PAT_ID") or ""),
                "contact_date": str(r.get("CONTACT_DATE") or ""),
                "is_hospital": enc_type in HOSPITAL_ENC_TYPES,
                "admit": None,
                "disch": None,
            }

    def _ingest_pat_enc_hsp(self, rows: list[dict]) -> None:
        for r in rows:
            csn = str(r["PAT_ENC_CSN_ID"])
            meta = self._encounter_meta.setdefault(csn, {})
            meta["is_hospital"] = True
            meta["admit"] = r.get("HOSP_ADMSN_TIME") and str(r["HOSP_ADMSN_TIME"])
            meta["disch"] = r.get("HOSP_DISCH_TIME") and str(r["HOSP_DISCH_TIME"])

    def _ingest_edg_current_icd10(self, rows: list[dict]) -> None:
        self._icd10_codes = rows

    def _ingest_clarity_eap(self, rows: list[dict]) -> None:
        self._procedures = rows

    def _ingest_order_med(self, rows: list[dict]) -> None:
        for r in rows:
            csn = str(r.get("PAT_ENC_CSN_ID") or "")
            if csn:
                self._meds_by_csn.setdefault(csn, []).append(r)

    def _ingest_order_proc(self, rows: list[dict]) -> None:
        for r in rows:
            if r.get("ORDER_ID"):
                self._orders_by_id[str(r["ORDER_ID"])] = r

    def _ingest_problem_list(self, rows: list[dict]) -> None:
        for r in rows:
            pat_id = str(r.get("PAT_ID") or "")
            if pat_id:
                self._problems_by_pat.setdefault(pat_id, []).append(r)

    # ── Queries ───────────────────────────────────────────────────────────────

    def get_hospital_csns(self) -> list[str]:
        """Return CSNs classified as hospital/ED/observation encounters."""
        return [csn for csn, m in self._encounter_meta.items() if m.get("is_hospital")]

    # ── Context formatters ────────────────────────────────────────────────────

    def format_hospital_csn_constraint(self) -> str:
        """Strict hospital-CSN filter for IP_FLWSHT_REC, V_PAT_ADT_LOCATION_HX, PAT_ENC_HSP."""
        hosp = self.get_hospital_csns()
        if not hosp:
            return ""
        csn_list = ", ".join(hosp[:50])
        return (
            "CRITICAL: This table MUST ONLY contain rows for hospital/ED/observation encounters.\n"
            f"Valid hospital encounter CSNs (ENC_TYPE_C 2=Inpatient, 3=ED, 4=Observation):\n"
            f"  {csn_list}\n"
            "Do NOT generate rows for outpatient or ambulatory CSNs."
        )

    def format_encounter_windows(self, hospital_only: bool = False) -> str:
        """Encounter date-range table for temporal coherence constraints."""
        if not self._encounter_meta:
            return ""
        lines = []
        for csn, m in sorted(self._encounter_meta.items()):
            if hospital_only and not m.get("is_hospital"):
                continue
            pat_id = m.get("pat_id", "")
            contact = m.get("contact_date", "")
            admit = m.get("admit")
            disch = m.get("disch")
            tag = "[HOSPITAL]" if m.get("is_hospital") else "[OUTPATIENT]"
            if admit:
                lines.append(f"  CSN {csn} (PAT {pat_id}): admit={admit}, discharge={disch or '?'} {tag}")
            else:
                lines.append(f"  CSN {csn} (PAT {pat_id}): date={contact} {tag}")
        if not lines:
            return ""
        return "Encounter date windows — all timestamps MUST fall within these ranges:\n" + "\n".join(lines)

    def format_icd10_reference(self, limit: int = 30) -> str:
        """ICD-10 code reference for PROBLEM_LIST and HSP_ACCT_DX_LIST generation."""
        if not self._icd10_codes:
            return ""
        codes = self._icd10_codes[:limit]
        lines = [
            f"  DX_ID={r['DX_ID']} | {r.get('DX_CODE', '')} | {r.get('DX_NAME', '')}"
            for r in codes
        ]
        return (
            "Generated ICD-10 codes — DX_CODE and DX_ID MUST come from this list exactly:\n"
            + "\n".join(lines)
        )

    def format_procedure_reference(self, limit: int = 25) -> str:
        """Procedure reference for ORDER_PROC PROC_ID assignment."""
        if not self._procedures:
            return ""
        procs = self._procedures[:limit]
        lines = [
            f"  PROC_ID={r['PROC_ID']} | {r.get('PROC_CODE', '')} | {r.get('PROC_NAME', '')}"
            for r in procs
        ]
        return (
            "Generated procedures from CLARITY_EAP — PROC_ID in ORDER_PROC MUST come from this list:\n"
            + "\n".join(lines)
        )

    def format_meds_by_encounter(self) -> str:
        """Per-encounter medication summary for HNO_NOTE_TEXT narrative grounding."""
        if not self._meds_by_csn:
            return ""
        lines = ["Medications ordered per encounter (reference these in clinical note text):"]
        for csn, meds in sorted(self._meds_by_csn.items()):
            med_strs = [
                " ".join(filter(None, [
                    str(m.get("MED_NAME") or ""),
                    str(m.get("DOSE") or ""),
                    str(m.get("DOSE_UNIT") or ""),
                ])).strip()
                for m in meds
            ]
            lines.append(f"  CSN {csn}: {', '.join(filter(None, med_strs))}")
        return "\n".join(lines)

    def format_order_timestamps(self) -> str:
        """ORDER_PROC timestamps for ORDER_RESULTS temporal validation."""
        if not self._orders_by_id:
            return ""
        lines = ["ORDER_PROC timestamps — RESULT_TIME in ORDER_RESULTS MUST be after ORDER_TIME:"]
        for order_id, row in sorted(self._orders_by_id.items()):
            ot = row.get("ORDER_TIME") or "unknown"
            csn = row.get("PAT_ENC_CSN_ID", "")
            proc = row.get("PROC_NAME") or ""
            lines.append(f"  ORDER_ID={order_id} (CSN {csn}, {proc}): ordered at {ot}")
        return "\n".join(lines)

    def format_problems_for_notes(self) -> str:
        """Patient problem list summary for HNO_NOTE_TEXT narrative grounding."""
        if not self._problems_by_pat:
            return ""
        lines = ["Patient active problems (reference in clinical notes):"]
        for pat_id, problems in sorted(self._problems_by_pat.items()):
            active = [
                p.get("PROBLEM_NAME") or p.get("DX_CODE") or ""
                for p in problems
                if p.get("STATUS_C") in (1, None)
            ]
            if active:
                lines.append(f"  PAT_ID {pat_id}: {', '.join(filter(None, active))}")
        return "\n".join(lines) if len(lines) > 1 else ""

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def clear(self) -> None:
        """Reset all state (used between batches if needed)."""
        self._encounter_meta.clear()
        self._meds_by_csn.clear()
        self._orders_by_id.clear()
        self._problems_by_pat.clear()
        self._icd10_codes.clear()
        self._procedures.clear()
