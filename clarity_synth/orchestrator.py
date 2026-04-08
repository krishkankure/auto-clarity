"""
Orchestrator — coordinates the full multi-table generation pipeline.

Features
--------
- Phases are strictly sequential; tables *within* a phase are generated in parallel
  via ThreadPoolExecutor (prompts built first, then API calls overlap, then results
  processed sequentially to keep IdRegistry writes thread-safe).
- Batching: >20 patients are split into BATCH_SIZE chunks.  The ID Registry
  accumulates across batches (for FK validation); each batch's child-table prompts
  are constrained to the current batch's patient IDs.
- DataRegistry ingests every successfully-generated table to provide rich semantic
  context (encounter dates, ICD-10/procedure references, medication lists) to
  downstream table prompts, enforcing logical consistency across tables.
"""
from __future__ import annotations

import contextlib
import json
import math
import os
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

from rich.console import Console

from .context_builder import DataRegistry
from .generator import Generator
from .id_registry import IdRegistry
from .prompts.builder import build_prompt, estimate_row_count
from .schema import GENERATION_PHASES, get_schema
from .writer import ensure_output_dir, write_psv_file

console = Console()

BATCH_SIZE = 20


class Orchestrator:
    def __init__(self, config: dict) -> None:
        if config.get("seed") is not None:
            random.seed(config["seed"])

        self.config = config
        self.id_registry = IdRegistry()
        self.data_registry = DataRegistry()
        self.generator = Generator(config)
        self.warnings: list[str] = []
        self.errors: list[str] = []
        self.table_results: dict[str, dict] = {}

        # Batch-mode state (set during _run_batched)
        self._batching: bool = False
        self._batch_pat_ids: list[str] = []
        self._pre_batch_pat_ids: set[str] = set()

    # ── Public entry point ────────────────────────────────────────────────────

    def run(self) -> dict:
        """Run the full generation pipeline and return a summary dict."""
        ensure_output_dir(self.config["output"])

        patients = self.config["patients"]
        if patients > BATCH_SIZE:
            total_rows = self._run_batched(patients)
        else:
            total_rows = self._run_all_phases(self.config, is_first=True)

        self._write_manifest(len(self.table_results), total_rows)
        return {
            "tables_generated": len(self.table_results),
            "total_rows": total_rows,
            "api_calls": self.generator.get_usage_summary()["api_calls"],
            "warnings": self.warnings,
        }

    # ── Batching ──────────────────────────────────────────────────────────────

    def _run_batched(self, total_patients: int) -> int:
        """Split patients into ≤BATCH_SIZE chunks and run all phases per chunk."""
        num_batches = math.ceil(total_patients / BATCH_SIZE)
        self._batching = True
        grand_total = 0

        for batch_idx in range(num_batches):
            batch_size = min(BATCH_SIZE, total_patients - batch_idx * BATCH_SIZE)
            is_first = batch_idx == 0

            console.print(
                f"\n[bold blue]── Batch {batch_idx + 1}/{num_batches} "
                f"({batch_size} patients) ──[/bold blue]"
            )

            # Snapshot current PAT_IDs so we can identify new ones after PATIENT gen.
            self._pre_batch_pat_ids = set(self.id_registry.get_ids("PATIENT", "PAT_ID"))
            self._batch_pat_ids = []

            batch_config = {**self.config, "patients": batch_size}
            # Reset the semantic DataRegistry each batch so context only reflects the
            # current batch's generated data (avoids cross-batch narrative leakage).
            self.data_registry.clear()

            grand_total += self._run_all_phases(batch_config, is_first=is_first)

        self._batching = False
        return grand_total

    # ── Phase loop ────────────────────────────────────────────────────────────

    def _run_all_phases(self, config: dict, *, is_first: bool) -> int:
        """Iterate through all generation phases and return total valid rows written."""
        total = 0
        for phase in GENERATION_PHASES:
            if config.get("verbose"):
                console.print(
                    f"\n[bold blue]── Phase {phase['phase']}: {phase['label']} ──[/bold blue]"
                )
            total += self._run_phase(phase, config, is_first=is_first)
        return total

    def _run_phase(self, phase: dict, config: dict, *, is_first: bool) -> int:
        """
        Run one generation phase.

        Steps:
          1. Build all prompts (sequential — safe read of IdRegistry/DataRegistry).
          2. Generate all table data (parallel API calls via ThreadPoolExecutor).
          3. Process results sequentially (FK validation, IdRegistry writes, PSV output).
        """
        # ── Step 1: build prompts ─────────────────────────────────────────────
        jobs: list[tuple[str, dict, str]] = []  # (table_name, schema, prompt)
        for table_name in phase["tables"]:
            if not config.get("include_notes", True) and table_name == "HNO_NOTE_TEXT":
                if config.get("verbose"):
                    console.print(f"  [dim]⊘ Skipping {table_name} (--no-include-notes)[/dim]")
                continue

            schema = get_schema(table_name)
            target_rows = estimate_row_count(table_name, config, self.id_registry)
            extra_ctx = self._build_extra_context(table_name)
            prompt = build_prompt(
                table_name=table_name,
                user_prompt=config["prompt"],
                id_registry=self.id_registry,
                target_rows=target_rows,
                extra_context=extra_ctx,
                seed=config.get("seed"),
            )
            jobs.append((table_name, schema, prompt))

        if not jobs:
            return 0

        # ── Step 2: generate in parallel ─────────────────────────────────────
        raw: dict[str, list[dict] | Exception] = {}

        verbose = config.get("verbose", False)
        if len(jobs) == 1:
            name, _, prompt = jobs[0]
            status_ctx: Any = (
                console.status(f"Generating {name}...", spinner="dots")
                if not verbose
                else contextlib.nullcontext()
            )
            with status_ctx:
                try:
                    raw[name] = self.generator.generate_table_data(name, prompt)
                except Exception as e:
                    raw[name] = e
        else:
            status_ctx = (
                console.status(f"Generating {phase['label']}...", spinner="dots")
                if not verbose
                else contextlib.nullcontext()
            )
            with status_ctx:
                with ThreadPoolExecutor(max_workers=min(len(jobs), 6)) as pool:
                    future_map = {
                        pool.submit(self.generator.generate_table_data, name, prompt): name
                        for name, _, prompt in jobs
                    }
                    for future in as_completed(future_map):
                        name = future_map[future]
                        try:
                            raw[name] = future.result()
                        except Exception as e:
                            raw[name] = e

        # ── Step 3: process results in original phase order ───────────────────
        phase_total = 0
        for table_name, schema, _ in jobs:
            rows_or_exc = raw.get(table_name, RuntimeError(f"No result for {table_name}"))
            row_count = self._process_table_result(
                table_name, schema, rows_or_exc, is_first=is_first
            )

            result_info = self.table_results.get(table_name, {})
            if not verbose:
                if "error" in result_info:
                    console.print(f"  [red]✗[/red] {table_name} — ERROR")
                else:
                    n = result_info.get("rows", 0)
                    console.print(f"  [green]✓[/green] {table_name} — {n} rows")

            if row_count is not None:
                phase_total += row_count
                # After PATIENT is processed in batch mode, record new PAT_IDs.
                if table_name == "PATIENT" and self._batching:
                    all_ids = set(self.id_registry.get_ids("PATIENT", "PAT_ID"))
                    self._batch_pat_ids = list(all_ids - self._pre_batch_pat_ids)

        return phase_total

    # ── Per-table result processing ───────────────────────────────────────────

    def _process_table_result(
        self,
        table_name: str,
        schema: dict,
        rows_or_exc: list[dict] | Exception,
        *,
        is_first: bool,
    ) -> int | None:
        """
        Validate FK integrity, register IDs, ingest into DataRegistry, write PSV.

        Returns row count on success; None on error.
        """
        if isinstance(rows_or_exc, Exception):
            msg = f"Failed to generate {table_name}: {rows_or_exc}"
            self.errors.append(msg)
            if self.config.get("verbose"):
                console.print(f"  [red]✗ {msg}[/red]")
            write_psv_file(self.config["output"], table_name, [], append=not is_first)
            self.table_results[table_name] = {
                "rows": 0,
                "invalid_rows": 0,
                "file": f"{table_name}.psv",
                "error": str(rows_or_exc),
            }
            return None

        rows: list[dict] = rows_or_exc
        result = self.id_registry.validate_foreign_keys(
            table_name, rows, schema["foreign_keys"]
        )
        valid, invalid, fk_errors = result["valid"], result["invalid"], result["errors"]

        if fk_errors:
            self.warnings.extend(f"FK violation in {table_name}: {e}" for e in fk_errors)
            if self.config.get("verbose"):
                for err in fk_errors:
                    console.print(f"  [yellow]⚠ {err}[/yellow]")

        self.id_registry.register_table(table_name, valid)
        self.data_registry.ingest(table_name, valid)

        write_psv_file(self.config["output"], table_name, valid, append=not is_first)

        self.table_results[table_name] = {
            "rows": len(valid),
            "invalid_rows": len(invalid),
            "file": f"{table_name}.psv",
        }

        if self.config.get("verbose"):
            console.print(
                f"  [green]✓ {table_name}: {len(valid)} rows written[/green]"
            )
            if invalid:
                console.print(
                    f"  [yellow]  {len(invalid)} rows dropped (FK violations)[/yellow]"
                )

        return len(valid)

    # ── Semantic context building ─────────────────────────────────────────────

    def _build_extra_context(self, table_name: str) -> dict | None:
        """
        Assemble a table-specific extra_context dict from DataRegistry state.

        This is what drives cross-table consistency: each downstream table
        receives formatted strings that constrain its prompt to reference
        only IDs, codes, and timestamps that were actually generated.
        """
        ctx: dict[str, str] = {}
        dr = self.data_registry

        # ── Batch constraint: focus child tables on the current batch ──────────
        if self._batching and self._batch_pat_ids:
            schema = get_schema(table_name)
            has_pat_fk = any(fk["column"] == "PAT_ID" for fk in schema["foreign_keys"])
            has_csn_fk = any(
                fk["column"] == "PAT_ENC_CSN_ID" for fk in schema["foreign_keys"]
            )
            if has_pat_fk or has_csn_fk:
                ids_str = ", ".join(self._batch_pat_ids[:30])
                ctx["IMPORTANT — Current batch patient IDs only"] = (
                    f"ONLY generate rows for the {len(self._batch_pat_ids)} patient IDs "
                    f"in this batch. Do NOT reference patient IDs from prior batches:\n  {ids_str}"
                )

        # ── Hospital-only tables ───────────────────────────────────────────────
        if table_name in {"PAT_ENC_HSP", "IP_FLWSHT_REC", "V_PAT_ADT_LOCATION_HX"}:
            hosp_constraint = dr.format_hospital_csn_constraint()
            if hosp_constraint:
                ctx["Hospital-encounter constraint"] = hosp_constraint
            windows = dr.format_encounter_windows(hospital_only=True)
            if windows:
                ctx["Hospital encounter date windows"] = windows

        # ── Encounter date windows for temporal coherence ─────────────────────
        elif table_name in {
            "ORDER_PROC", "ORDER_MED", "HNO_INFO", "ORDER_RESULTS", "IP_FLWSHT_MEAS"
        }:
            windows = dr.format_encounter_windows()
            if windows:
                ctx["Encounter date windows"] = windows

        # ── ICD-10 cross-reference for diagnosis tables ───────────────────────
        if table_name in {"PROBLEM_LIST", "HSP_ACCT_DX_LIST"}:
            icd = dr.format_icd10_reference()
            if icd:
                ctx["ICD-10 codes (use ONLY these DX_IDs and DX_CODEs)"] = icd

        # ── Procedure cross-reference for ORDER_PROC ──────────────────────────
        if table_name == "ORDER_PROC":
            procs = dr.format_procedure_reference()
            if procs:
                ctx["Available procedures from CLARITY_EAP"] = procs

        # ── Medication + problem context for clinical notes ───────────────────
        if table_name == "HNO_NOTE_TEXT":
            meds = dr.format_meds_by_encounter()
            if meds:
                ctx["Medications per encounter (reference in note text)"] = meds
            problems = dr.format_problems_for_notes()
            if problems:
                ctx["Patient active problems (reference in note text)"] = problems
            windows = dr.format_encounter_windows()
            if windows:
                ctx["Encounter date windows"] = windows

        # ── Order timestamps for ORDER_RESULTS ───────────────────────────────
        if table_name == "ORDER_RESULTS":
            timestamps = dr.format_order_timestamps()
            if timestamps:
                ctx["Order timestamps"] = timestamps

        return ctx or None

    # ── Manifest ──────────────────────────────────────────────────────────────

    def _write_manifest(self, tables_generated: int, total_rows: int) -> None:
        usage = self.generator.get_usage_summary()
        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "clarity_synth_version": "0.1.0",
            "model": self.config["model"],
            "prompt": self.config["prompt"],
            "patient_count": self.config["patients"],
            "encounters_per_patient": self.config["encounters_per_patient"],
            "seed": self.config.get("seed"),
            "tables": self.table_results,
            "summary": {
                "tables_generated": tables_generated,
                "total_rows": total_rows,
            },
            "api_usage": {
                "api_calls": usage["api_calls"],
                "total_tokens": {
                    "input": usage["input_tokens"],
                    "output": usage["output_tokens"],
                },
            },
            "warnings": self.warnings,
            "errors": self.errors,
        }
        path = os.path.join(self.config["output"], "_manifest.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
