ORDER_PROC = {
    "name": "ORDER_PROC",
    "purpose": "Procedure/lab/imaging order header",
    "grain": "One row per order",
    "primary_key": ["ORDER_ID"],
    "foreign_keys": [
        {"column": "PAT_ID",         "references": {"table": "PATIENT", "column": "PAT_ID"}},
        {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC", "column": "PAT_ENC_CSN_ID"}},
    ],
    "columns": [
        {"name": "ORDER_ID",          "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Unique order identifier"},
        {"name": "PAT_ID",            "type": "VARCHAR(18)",  "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "PAT_ENC_CSN_ID",    "type": "NUMERIC(18)",  "nullable": False, "key": "FK", "description": "Encounter CSN"},
        {"name": "PROC_ID",           "type": "NUMERIC(18)",  "nullable": True,  "key": "FK", "description": "Procedure master ID from CLARITY_EAP"},
        {"name": "PROC_NAME",         "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Procedure display name"},
        {"name": "ORDER_TIME",        "type": "DATETIME",     "nullable": True,  "key": "",   "description": "Order placement timestamp"},
        {"name": "RESULT_TIME",       "type": "DATETIME",     "nullable": True,  "key": "",   "description": "Result available timestamp"},
        {"name": "ORDER_STATUS_C",    "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Order status category"},
        {"name": "AUTHRZING_PROV_ID", "type": "VARCHAR(18)",  "nullable": True,  "key": "",   "description": "Authorizing provider ID"},
    ],
    "generation_hints": {
        "rows_per": "0-5 per encounter",
        "notes": "ORDER_TIME must be >= PAT_ENC.CONTACT_DATE. RESULT_TIME >= ORDER_TIME. PROC_ID should reference CLARITY_EAP when available.",
    },
}
