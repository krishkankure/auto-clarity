PAT_ENC = {
    "name": "PAT_ENC",
    "purpose": "Universal encounter spine — all encounter types live here",
    "grain": "One row per encounter",
    "primary_key": ["PAT_ENC_CSN_ID"],
    "foreign_keys": [
        {"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}},
    ],
    "columns": [
        {"name": "PAT_ENC_CSN_ID",    "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Contact serial number (encounter ID)"},
        {"name": "PAT_ID",            "type": "VARCHAR(18)",  "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "PAT_ENC_DATE_REAL", "type": "FLOAT",        "nullable": False, "key": "",   "description": "Sortable serial date (e.g. 66500.0 ≈ Jan 2022)"},
        {"name": "CONTACT_DATE",      "type": "DATE",         "nullable": False, "key": "",   "description": "Human-readable encounter date"},
        {"name": "CONTACT_TIME",      "type": "TIME",         "nullable": True,  "key": "",   "description": "Encounter time of day"},
        {"name": "ENC_TYPE_C",        "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Encounter type: 1=Ambulatory/Office, 2=Inpatient, 3=Emergency/ED, 4=Observation, 5=Telephone. Types 2/3/4 are hospital encounters and MUST get PAT_ENC_HSP rows."},
        {"name": "ENC_TYPE_TITLE",    "type": "VARCHAR(100)", "nullable": True,  "key": "",   "description": "Deprecated display label — derive from ENC_TYPE_C"},
        {"name": "APPT_STATUS_C",     "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Appointment status category"},
        {"name": "DEPARTMENT_ID",     "type": "NUMERIC(18)",  "nullable": True,  "key": "FK", "description": "Department identifier"},
        {"name": "PRIMARY_LOC_ID",    "type": "NUMERIC(18)",  "nullable": True,  "key": "",   "description": "Primary location"},
        {"name": "SERV_AREA_ID",      "type": "NUMERIC(18)",  "nullable": True,  "key": "",   "description": "Service area"},
        {"name": "COVERAGE_ID",       "type": "NUMERIC(18)",  "nullable": True,  "key": "",   "description": "Coverage/payer link"},
        {"name": "INPATIENT_DATA_ID", "type": "NUMERIC(18)",  "nullable": True,  "key": "",   "description": "Legacy inpatient data link"},
        {"name": "VISIT_PROV_ID",     "type": "VARCHAR(18)",  "nullable": True,  "key": "",   "description": "Visit provider ID"},
        {"name": "AGE",               "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Deprecated — derive from BIRTH_DATE + CONTACT_DATE"},
    ],
    "generation_hints": {
        "rows_per": "config.encounters_per_patient per patient",
        "notes": (
            "ENC_TYPE_C values: 1=Ambulatory/Office Visit, 2=Inpatient, 3=Emergency/ED, "
            "4=Observation/Short Stay, 5=Telephone. Approximately 40% of encounters should be "
            "hospital types (ENC_TYPE_C 2, 3, or 4). Only hospital encounters will later receive "
            "PAT_ENC_HSP, IP_FLWSHT_REC, and V_PAT_ADT_LOCATION_HX rows. "
            "PAT_ENC_DATE_REAL should be a floating-point serial date (e.g., 66500.0 ≈ Jan 2022, "
            "67000.0 ≈ Apr 2023). Set ENC_TYPE_TITLE to a human-readable label matching ENC_TYPE_C."
        ),
    },
}
