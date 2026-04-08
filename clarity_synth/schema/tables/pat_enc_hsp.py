PAT_ENC_HSP = {
    "name": "PAT_ENC_HSP",
    "purpose": "Hospital/inpatient encounter extension — only for hospital, ED, observation encounters",
    "grain": "One row per hospital encounter",
    "primary_key": ["PAT_ENC_CSN_ID"],
    "foreign_keys": [
        {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC",  "column": "PAT_ENC_CSN_ID"}},
        {"column": "PAT_ID",         "references": {"table": "PATIENT",  "column": "PAT_ID"}},
    ],
    "columns": [
        {"name": "PAT_ENC_CSN_ID",     "type": "NUMERIC(18)", "nullable": False, "key": "PK/FK", "description": "Encounter CSN"},
        {"name": "PAT_ID",             "type": "VARCHAR(18)", "nullable": False, "key": "FK",    "description": "Patient identifier"},
        {"name": "HSP_ACCOUNT_ID",     "type": "NUMERIC(18)", "nullable": False, "key": "",      "description": "Hospital account (HAR) ID"},
        {"name": "ADT_SERV_AREA_ID",   "type": "NUMERIC(18)", "nullable": True,  "key": "",      "description": "ADT service area"},
        {"name": "DEPARTMENT_ID",      "type": "NUMERIC(18)", "nullable": True,  "key": "",      "description": "Department"},
        {"name": "HOSP_ADMSN_TIME",    "type": "DATETIME",    "nullable": True,  "key": "",      "description": "Hospital admission time"},
        {"name": "HOSP_DISCH_TIME",    "type": "DATETIME",    "nullable": True,  "key": "",      "description": "Hospital discharge time"},
        {"name": "MU_HOSP_ADMSN_TIME", "type": "DATETIME",    "nullable": True,  "key": "",      "description": "Meaningful-use admission time"},
        {"name": "PAT_CLASS_C",        "type": "INTEGER",     "nullable": True,  "key": "",      "description": "Patient class (inpatient, obs, ED, etc.)"},
    ],
    "generation_hints": {
        "rows_per": "Subset of PAT_ENC — only inpatient/ED/obs encounters",
        "notes": "Only create rows for encounters where ENC_TYPE_C indicates hospital, ED, or observation. HSP_ACCOUNT_ID is the key that unlocks HAR-level diagnoses.",
    },
}
