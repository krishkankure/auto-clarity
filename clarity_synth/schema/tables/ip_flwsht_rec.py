IP_FLWSHT_REC = {
    "name": "IP_FLWSHT_REC",
    "purpose": "Flowsheet record/group header",
    "grain": "One row per flowsheet record",
    "primary_key": ["FSD_ID"],
    "foreign_keys": [
        {"column": "PAT_ID",         "references": {"table": "PATIENT", "column": "PAT_ID"}},
        {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC", "column": "PAT_ENC_CSN_ID"}},
    ],
    "columns": [
        {"name": "FSD_ID",           "type": "NUMERIC(18)", "nullable": False, "key": "PK", "description": "Flowsheet data ID"},
        {"name": "PAT_ID",           "type": "VARCHAR(18)", "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "PAT_ENC_CSN_ID",   "type": "NUMERIC(18)", "nullable": False, "key": "FK", "description": "Encounter CSN"},
        {"name": "FLOWSHEET_REC_ID", "type": "NUMERIC(18)", "nullable": False, "key": "",   "description": "Flowsheet record identifier"},
        {"name": "FLO_TEMPLATE_ID",  "type": "NUMERIC(18)", "nullable": True,  "key": "",   "description": "Template ID"},
        {"name": "RECORDED_TIME",    "type": "DATETIME",    "nullable": True,  "key": "",   "description": "Recording timestamp"},
    ],
    "generation_hints": {
        "rows_per": "0-4 per hospital encounter (not ambulatory)",
        "notes": "Only generate for inpatient/ED encounters. RECORDED_TIME within encounter date range.",
    },
}
