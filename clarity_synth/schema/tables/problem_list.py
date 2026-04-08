PROBLEM_LIST = {
    "name": "PROBLEM_LIST",
    "purpose": "Longitudinal patient problem ledger — NOT encounter-specific",
    "grain": "One row per problem record",
    "primary_key": ["PROBLEM_LIST_ID"],
    "foreign_keys": [
        {"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}},
    ],
    "columns": [
        {"name": "PROBLEM_LIST_ID", "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Unique problem identifier"},
        {"name": "PAT_ID",          "type": "VARCHAR(18)",  "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "DX_ID",           "type": "NUMERIC(18)",  "nullable": True,  "key": "",   "description": "Internal diagnosis ID"},
        {"name": "DX_CODE",         "type": "VARCHAR(20)",  "nullable": True,  "key": "",   "description": "ICD-10 code"},
        {"name": "PROBLEM_NAME",    "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Problem display name"},
        {"name": "ONSET_DATE",      "type": "DATE",         "nullable": True,  "key": "",   "description": "Problem onset date"},
        {"name": "RESOLVED_DATE",   "type": "DATE",         "nullable": True,  "key": "",   "description": "Problem resolution date"},
        {"name": "STATUS_C",        "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Problem status (1=Active, 2=Inactive, 3=Resolved)"},
        {"name": "SHOW_IN_MYC_YN",  "type": "CHAR(1)",      "nullable": True,  "key": "",   "description": "Visible in MyChart flag"},
    ],
    "generation_hints": {
        "rows_per": "2-8 per patient",
        "notes": "Chronic/longitudinal conditions. Mix of active and resolved. DX_CODEs should use codes from EDG_CURRENT_ICD10 when available.",
    },
}
