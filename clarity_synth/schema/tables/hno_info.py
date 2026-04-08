HNO_INFO = {
    "name": "HNO_INFO",
    "purpose": "Clinical note metadata",
    "grain": "One row per note",
    "primary_key": ["NOTE_ID"],
    "foreign_keys": [
        {"column": "PAT_ID",         "references": {"table": "PATIENT", "column": "PAT_ID"}},
        {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC", "column": "PAT_ENC_CSN_ID"}},
    ],
    "columns": [
        {"name": "NOTE_ID",           "type": "VARCHAR(18)", "nullable": False, "key": "PK", "description": "Unique note identifier"},
        {"name": "PAT_ID",            "type": "VARCHAR(18)", "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "PAT_ENC_CSN_ID",    "type": "NUMERIC(18)", "nullable": False, "key": "FK", "description": "Encounter CSN"},
        {"name": "NOTE_TYPE_C",       "type": "INTEGER",     "nullable": True,  "key": "",   "description": "Note type category"},
        {"name": "NOTE_STATUS_C",     "type": "INTEGER",     "nullable": True,  "key": "",   "description": "Note status (signed/addended/etc.)"},
        {"name": "AUTHOR_USER_ID",    "type": "VARCHAR(18)", "nullable": True,  "key": "",   "description": "Authoring provider ID"},
        {"name": "CREATE_INSTANT",    "type": "DATETIME",    "nullable": True,  "key": "",   "description": "Note creation timestamp"},
        {"name": "FILE_TIME",         "type": "DATETIME",    "nullable": True,  "key": "",   "description": "Note filing timestamp"},
        {"name": "COSIGN_STATUS_C",   "type": "INTEGER",     "nullable": True,  "key": "",   "description": "Cosign status category"},
        {"name": "INPATIENT_DATA_ID", "type": "NUMERIC(18)", "nullable": True,  "key": "",   "description": "Legacy inpatient data link"},
    ],
    "generation_hints": {
        "rows_per": "0-3 per encounter",
        "notes": "CREATE_INSTANT must be >= PAT_ENC.CONTACT_DATE. FILE_TIME >= CREATE_INSTANT.",
    },
}
