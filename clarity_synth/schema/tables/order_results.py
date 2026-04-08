ORDER_RESULTS = {
    "name": "ORDER_RESULTS",
    "purpose": "Result components for orders",
    "grain": "One row per result component",
    "primary_key": ["ORDER_ID", "LINE"],
    "foreign_keys": [
        {"column": "ORDER_ID",        "references": {"table": "ORDER_PROC", "column": "ORDER_ID"}},
        {"column": "PAT_ENC_CSN_ID",  "references": {"table": "PAT_ENC",   "column": "PAT_ENC_CSN_ID"}},
    ],
    "columns": [
        {"name": "ORDER_ID",        "type": "NUMERIC(18)",  "nullable": False, "key": "FK/PK", "description": "Parent order identifier"},
        {"name": "PAT_ENC_CSN_ID",  "type": "NUMERIC(18)",  "nullable": False, "key": "FK",    "description": "Encounter CSN"},
        {"name": "LINE",            "type": "INTEGER",      "nullable": False, "key": "PK",    "description": "Result line number"},
        {"name": "COMPONENT_ID",    "type": "NUMERIC(18)",  "nullable": True,  "key": "",      "description": "Component identifier"},
        {"name": "COMPONENT_NAME",  "type": "VARCHAR(200)", "nullable": True,  "key": "",      "description": "Component display name (e.g., WBC, Hemoglobin)"},
        {"name": "RESULT_VALUE",    "type": "VARCHAR(500)", "nullable": True,  "key": "",      "description": "Result value (string)"},
        {"name": "RESULT_NUM",      "type": "FLOAT",        "nullable": True,  "key": "",      "description": "Numeric result value"},
        {"name": "RESULT_UNIT",     "type": "VARCHAR(50)",  "nullable": True,  "key": "",      "description": "Unit of measure"},
        {"name": "REFERENCE_RANGE", "type": "VARCHAR(100)", "nullable": True,  "key": "",      "description": "Normal range string"},
        {"name": "ABNORMAL_FLAG_C", "type": "INTEGER",      "nullable": True,  "key": "",      "description": "Abnormal flag category"},
        {"name": "RESULT_TIME",     "type": "DATETIME",     "nullable": True,  "key": "",      "description": "Result timestamp"},
    ],
    "generation_hints": {
        "rows_per": "1-10 per order (lab panels have multiple components)",
        "notes": "RESULT_TIME >= ORDER_PROC.ORDER_TIME. Use clinically realistic ranges.",
    },
}
