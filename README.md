# clarity-synth

A Python CLI that generates a local folder of synthetic Epic Clarity data as pipe-separated value (PSV) files. Describe the patient population and clinical scenarios you need in plain English, supply an Anthropic API key, and receive a directory of 18 PSV files — fully synthetic, relationally coherent, and ready for EHR pipeline development.

## Why this exists

Building EHR extraction pipelines, cohort generators, chart review tools, or agentic clinical workflows requires realistic relational data that looks like Epic Clarity. Getting access to a real Clarity instance or de-identified datasets is slow, expensive, and gated behind IRB and compliance. This tool eliminates that bottleneck: describe what you need in plain English, and get a working sandbox in seconds.

---

## Quickstart

### 1. Install

Requires Python 3.11+.

```bash
pip install clarity-synth
```

Or install from source:

```bash
git clone https://github.com/your-org/clarity-synth.git
cd clarity-synth
pip install -e .
```

### 2. Set your API key

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Or pass it inline with `--api-key`. If neither is provided, the CLI will prompt interactively. The key is never written to disk.

### 3. Generate

```bash
clarity-synth generate \
  --prompt "10 cardiology patients with heart failure, including inpatient admissions and echo orders" \
  --patients 10 \
  --output ./clarity_sandbox
```

That's it. The output directory will contain 18 PSV files and a `_manifest.json` when complete.

---

## Installation options

### pip (recommended)

```bash
pip install clarity-synth
```

### From source (editable install for development)

```bash
git clone https://github.com/your-org/clarity-synth.git
cd clarity-synth
pip install -e ".[dev]"   # installs pytest for running tests
```

### Virtual environment (recommended for isolation)

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install clarity-synth
```

---

## CLI reference

```
clarity-synth generate [OPTIONS]
```

| Option | Default | Description |
|---|---|---|
| `--prompt TEXT` | required | Natural-language scenario description |
| `--patients INT` | 5 | Number of patients to generate (1–200) |
| `--output PATH` | `./clarity_output` | Output directory |
| `--api-key TEXT` | env var | Anthropic API key (or set `ANTHROPIC_API_KEY`) |
| `--model TEXT` | `claude-sonnet-4-20250514` | Claude model to use |
| `--encounters-per-patient INT` | 3 | Average encounters per patient (1–20) |
| `--include-notes / --no-include-notes` | include | Generate clinical note text (HNO_NOTE_TEXT) |
| `--seed INT` | none | Reproducibility seed for consistent runs |
| `--verbose` | off | Print per-table generation progress |
| `--yes / -y` | off | Skip cost confirmation prompt |

### Examples

```bash
# Minimal — uses all defaults, prompts for API key if not set
clarity-synth generate --prompt "5 patients with type 2 diabetes"

# Oncology cohort with notes, specific output path
clarity-synth generate \
  --prompt "8 oncology patients with lung cancer, chemotherapy orders, and progress notes" \
  --patients 8 \
  --encounters-per-patient 4 \
  --output ./onc_sandbox \
  --include-notes

# Reproducible run (same seed → same structure)
clarity-synth generate \
  --prompt "3 cardiology patients post-CABG" \
  --patients 3 \
  --seed 42

# Large batch, skip cost confirmation
clarity-synth generate \
  --prompt "50 ED patients with chest pain workups" \
  --patients 50 \
  --yes

# Verbose output, no clinical notes
clarity-synth generate \
  --prompt "10 ICU patients with sepsis" \
  --patients 10 \
  --no-include-notes \
  --verbose
```

---

## Output structure

```
clarity_output/
  PATIENT.psv
  PATIENT_RACE.psv
  PAT_ENC.psv
  PAT_ENC_HSP.psv
  HSP_ACCT_DX_LIST.psv
  PROBLEM_LIST.psv
  ALLERGY.psv
  HNO_INFO.psv
  HNO_NOTE_TEXT.psv
  ORDER_PROC.psv
  ORDER_RESULTS.psv
  ORDER_MED.psv
  IP_FLWSHT_REC.psv
  IP_FLWSHT_MEAS.psv
  IP_FLO_GP_DATA.psv
  V_PAT_ADT_LOCATION_HX.psv
  EDG_CURRENT_ICD10.psv
  CLARITY_EAP.psv
  _manifest.json
```

Files are pipe-delimited (`|`) with a header row. NULL values are empty strings between pipes. The `_manifest.json` contains generation metadata: timestamp, model, prompt, row counts per table, token usage, warnings, and errors.

---

## How it works

1. CLI validates arguments, resolves the API key, and shows an estimated cost.
2. The Orchestrator walks a 6-phase table dependency graph. Tables within a phase are generated in parallel; phases are sequential.
3. For each table, a prompt is assembled with: the user's scenario, full column schema, available parent IDs from the ID Registry, and semantic context from the Data Registry (encounter dates, ICD-10 codes, medications, etc.).
4. Claude returns a JSON array of row objects. The Generator parses and retries on malformed output.
5. FK integrity is validated against the ID Registry. Invalid rows are dropped with warnings.
6. Valid rows are registered into the ID and Data registries, then serialized to PSV.
7. `_manifest.json` is written on completion.

### Cross-table consistency

The **Data Registry** (`context_builder.py`) is the primary mechanism for logical consistency across tables:

- **Hospital encounter filtering** — ENC_TYPE_C values 2 (Inpatient), 3 (ED), 4 (Observation) are classified as hospital encounters. PAT_ENC_HSP, IP_FLWSHT_REC, and V_PAT_ADT_LOCATION_HX only receive hospital CSNs.
- **ICD-10 cross-referencing** — PROBLEM_LIST and HSP_ACCT_DX_LIST prompts receive the DX_IDs generated for EDG_CURRENT_ICD10 and must use only those codes.
- **Procedure cross-referencing** — ORDER_PROC prompts receive the PROC_IDs generated for CLARITY_EAP.
- **Temporal coherence** — encounter date windows are injected into ORDER_PROC, ORDER_MED, HNO_INFO, ORDER_RESULTS, and IP_FLWSHT_MEAS prompts. Timestamps must fall within their parent encounter's window.
- **Narrative consistency** — HNO_NOTE_TEXT prompts receive the actual medication list and problem list for each encounter so note text references real orders.

---

## Generation phases

Tables must be generated in this order. Tables within the same phase run in parallel.

```
Phase 1 — Root and reference tables (no dependencies):
  PATIENT, EDG_CURRENT_ICD10, CLARITY_EAP

Phase 2 — Patient-level extensions:
  PATIENT_RACE       ← PATIENT
  PROBLEM_LIST       ← PATIENT, EDG_CURRENT_ICD10
  ALLERGY            ← PATIENT

Phase 3 — Encounter spine:
  PAT_ENC            ← PATIENT

Phase 4 — Encounter children:
  PAT_ENC_HSP        ← PAT_ENC  (hospital encounters only)
  HNO_INFO           ← PAT_ENC
  ORDER_PROC         ← PAT_ENC, CLARITY_EAP
  ORDER_MED          ← PAT_ENC
  IP_FLWSHT_REC      ← PAT_ENC  (hospital encounters only)
  V_PAT_ADT_LOCATION_HX ← PAT_ENC  (hospital encounters only)

Phase 5 — Grandchild tables:
  HSP_ACCT_DX_LIST   ← PAT_ENC_HSP, EDG_CURRENT_ICD10
  HNO_NOTE_TEXT      ← HNO_INFO
  ORDER_RESULTS      ← ORDER_PROC
  IP_FLWSHT_MEAS     ← IP_FLWSHT_REC

Phase 6 — Metadata:
  IP_FLO_GP_DATA     ← IP_FLWSHT_MEAS
```

---

## Canonical join patterns

These joins must work without orphaned rows on any generated dataset:

```sql
PATIENT.PAT_ID              = PAT_ENC.PAT_ID
PAT_ENC.PAT_ENC_CSN_ID      = PAT_ENC_HSP.PAT_ENC_CSN_ID
PAT_ENC_HSP.HSP_ACCOUNT_ID  = HSP_ACCT_DX_LIST.HSP_ACCOUNT_ID
PAT_ENC.PAT_ENC_CSN_ID      = HNO_INFO.PAT_ENC_CSN_ID
HNO_INFO.NOTE_ID             = HNO_NOTE_TEXT.NOTE_ID
PAT_ENC.PAT_ENC_CSN_ID      = ORDER_PROC.PAT_ENC_CSN_ID
ORDER_PROC.ORDER_ID          = ORDER_RESULTS.ORDER_ID
PAT_ENC.PAT_ENC_CSN_ID      = ORDER_MED.PAT_ENC_CSN_ID
PAT_ENC.PAT_ENC_CSN_ID      = IP_FLWSHT_REC.PAT_ENC_CSN_ID
IP_FLWSHT_REC.FSD_ID         = IP_FLWSHT_MEAS.FSD_ID
PAT_ENC.PAT_ENC_CSN_ID      = V_PAT_ADT_LOCATION_HX.PAT_ENC_CSN_ID
PATIENT.PAT_ID              = PROBLEM_LIST.PAT_ID
PATIENT.PAT_ID              = ALLERGY.PAT_ID
```

---

## Project structure

```
clarity-synth/
  pyproject.toml
  README.md
  LICENSE
  src/
    clarity_synth/
      cli.py                    # Click CLI entry point
      orchestrator.py           # 6-phase generation coordinator
      generator.py              # Anthropic SDK wrapper + retry logic
      writer.py                 # PSV serialization
      id_registry.py            # FK tracking and validation
      context_builder.py        # Cross-table semantic context (DataRegistry)
      cost_estimator.py         # Pre-generation token/cost estimation
      config.py                 # Argument resolution and validation
      schema/
        __init__.py             # Schema registry + GENERATION_PHASES
        tables/
          patient.py            # One file per table definition (18 total)
          patient_race.py
          pat_enc.py
          ...
      prompts/
        system.py               # Static system prompt for Claude
        builder.py              # Per-table prompt assembly
  tests/
    unit/
      test_schema.py
      test_id_registry.py
      test_writer.py
      test_builder.py
      test_context_builder.py
    integration/
      test_orchestrator.py
```

---

## Cost and batching

Before generation starts, the CLI prints an estimated cost based on table count, row targets, and the selected model's pricing. Runs estimated above **$2.00** require confirmation unless `--yes` is passed.

For more than 20 patients, generation is automatically split into batches of 20. The ID Registry persists across batches (for FK validation); PSV files are appended (headers written once). The Data Registry is cleared between batches to prevent cross-batch narrative leakage.

---

## Running tests

```bash
pip install -e ".[dev]"
python -m pytest
```

Tests use mocked API calls — no real Anthropic requests are made.

---

## Dependencies

| Package | Role |
|---|---|
| `anthropic` | Claude API SDK |
| `click` | CLI argument parsing |
| `rich` | Terminal output and spinners |
| `python-dotenv` | `.env` file loading for API key |

Python 3.11+ required.

---

## Error handling

- **Rate limits (429):** exponential backoff with jitter, up to 3 retries.
- **Malformed JSON from Claude:** retried once with an appended correction instruction.
- **FK validation failure:** invalid rows are dropped, logged as warnings in `_manifest.json`. The run continues.
- **Network errors:** retried up to 3 times with a 2-second base delay.
- **Generator exception:** recorded in `errors` in `_manifest.json`. The table gets an empty PSV and the run continues.
