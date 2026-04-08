ORDER_MED = {
    "name": "ORDER_MED",
    "purpose": "Medication orders",
    "grain": "One row per medication order",
    "primary_key": ["MED_ORDER_ID"],
    "foreign_keys": [
        {"column": "PAT_ID",         "references": {"table": "PATIENT", "column": "PAT_ID"}},
        {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC", "column": "PAT_ENC_CSN_ID"}},
    ],
    "columns": [
        {"name": "MED_ORDER_ID",   "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Unique medication order ID"},
        {"name": "PAT_ID",         "type": "VARCHAR(18)",  "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "PAT_ENC_CSN_ID", "type": "NUMERIC(18)",  "nullable": False, "key": "FK", "description": "Encounter CSN"},
        {"name": "MED_ID",         "type": "NUMERIC(18)",  "nullable": True,  "key": "",   "description": "Medication master ID"},
        {"name": "MED_NAME",       "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Medication display name"},
        {"name": "SIG",            "type": "VARCHAR(500)", "nullable": True,  "key": "",   "description": "Signature / directions"},
        {"name": "DOSE",           "type": "VARCHAR(50)",  "nullable": True,  "key": "",   "description": "Dose value"},
        {"name": "DOSE_UNIT",      "type": "VARCHAR(50)",  "nullable": True,  "key": "",   "description": "Dose unit"},
        {"name": "ROUTE_C",        "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Route category (15=Oral, 11=IV, 6=IM, etc.)"},
        {"name": "FREQ_C",         "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Frequency category"},
        {"name": "START_TIME",     "type": "DATETIME",     "nullable": True,  "key": "",   "description": "Order start time"},
        {"name": "END_TIME",       "type": "DATETIME",     "nullable": True,  "key": "",   "description": "Order end time"},
        {"name": "ORDER_STATUS_C", "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Order status category"},
    ],
    "generation_hints": {
        "rows_per": "0-8 per encounter",
        "notes": "START_TIME must be >= PAT_ENC.CONTACT_DATE. If note text mentions a med, it should appear here.",
    },
}
