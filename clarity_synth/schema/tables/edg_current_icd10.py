EDG_CURRENT_ICD10 = {
    "name": "EDG_CURRENT_ICD10",
    "purpose": "ICD-10 diagnosis terminology dictionary (reference table)",
    "grain": "One row per diagnosis code",
    "primary_key": ["DX_ID"],
    "foreign_keys": [],
    "columns": [
        {"name": "DX_ID",       "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Internal diagnosis identifier"},
        {"name": "DX_CODE",     "type": "VARCHAR(20)",  "nullable": False, "key": "",   "description": "ICD-10 code"},
        {"name": "DX_NAME",     "type": "VARCHAR(300)", "nullable": True,  "key": "",   "description": "Full diagnosis name"},
        {"name": "SHORT_NAME",  "type": "VARCHAR(100)", "nullable": True,  "key": "",   "description": "Short display name"},
        {"name": "ACTIVE_YN",   "type": "CHAR(1)",      "nullable": True,  "key": "",   "description": "Active flag"},
        {"name": "BILLABLE_YN", "type": "CHAR(1)",      "nullable": True,  "key": "",   "description": "Billable flag"},
        {"name": "HCC_GROUP",   "type": "VARCHAR(20)",  "nullable": True,  "key": "",   "description": "HCC risk group (optional)"},
    ],
    "generation_hints": {
        "rows_per": "20-50 codes relevant to the user's scenario",
        "notes": "Vocabulary/reference table. Generate codes relevant to the clinical scenario. These DX_IDs and DX_CODEs are referenced by PROBLEM_LIST and HSP_ACCT_DX_LIST.",
    },
}
