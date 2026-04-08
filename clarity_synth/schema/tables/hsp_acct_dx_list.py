HSP_ACCT_DX_LIST = {
    "name": "HSP_ACCT_DX_LIST",
    "purpose": "Hospital account final/coded diagnosis list — NOT the problem list",
    "grain": "One row per final diagnosis per hospital account",
    "primary_key": ["HSP_ACCOUNT_ID", "LINE"],
    "foreign_keys": [
        {"column": "HSP_ACCOUNT_ID", "references": {"table": "PAT_ENC_HSP", "column": "HSP_ACCOUNT_ID"}},
    ],
    "columns": [
        {"name": "HSP_ACCOUNT_ID",    "type": "NUMERIC(18)",  "nullable": False, "key": "FK/PK", "description": "Hospital account ID"},
        {"name": "LINE",              "type": "INTEGER",      "nullable": False, "key": "PK",    "description": "Diagnosis line number"},
        {"name": "DX_ID",             "type": "NUMERIC(18)",  "nullable": True,  "key": "",      "description": "Internal diagnosis ID"},
        {"name": "DX_CODE",           "type": "VARCHAR(20)",  "nullable": True,  "key": "",      "description": "ICD-10 code"},
        {"name": "DX_NAME",           "type": "VARCHAR(200)", "nullable": True,  "key": "",      "description": "Diagnosis display name"},
        {"name": "FINAL_DX_POA_C",    "type": "INTEGER",      "nullable": True,  "key": "",      "description": "Present on admission flag"},
        {"name": "DX_AFFECTS_DRG_YN", "type": "CHAR(1)",      "nullable": True,  "key": "",      "description": "Affects DRG flag"},
        {"name": "PRINCIPAL_DX_YN",   "type": "CHAR(1)",      "nullable": True,  "key": "",      "description": "Principal diagnosis flag"},
        {"name": "DX_SEQUENCE",       "type": "INTEGER",      "nullable": True,  "key": "",      "description": "Sequencing order"},
    ],
    "generation_hints": {
        "rows_per": "2-6 per hospital account",
        "notes": "Finalized billing diagnoses. Cleaner than note-derived or problem-list diagnoses. Exactly one row should have PRINCIPAL_DX_YN='Y'.",
    },
}
