PATIENT_RACE = {
    "name": "PATIENT_RACE",
    "purpose": "Multi-valued race/ethnicity records",
    "grain": "One or more rows per patient",
    "primary_key": ["PAT_ID", "LINE"],
    "foreign_keys": [
        {"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}},
    ],
    "columns": [
        {"name": "PAT_ID",         "type": "VARCHAR(18)",  "nullable": False, "key": "FK/PK", "description": "Patient identifier"},
        {"name": "LINE",           "type": "INTEGER",      "nullable": False, "key": "PK",    "description": "Line number within patient"},
        {"name": "PATIENT_RACE_C", "type": "INTEGER",      "nullable": True,  "key": "",      "description": "Race category code"},
        {"name": "RACE_NAME",      "type": "VARCHAR(100)", "nullable": True,  "key": "",      "description": "Display name for race"},
    ],
    "generation_hints": {
        "rows_per": "1-3 per patient",
        "notes": "Allow multiple race rows per patient for multi-racial modeling.",
    },
}
