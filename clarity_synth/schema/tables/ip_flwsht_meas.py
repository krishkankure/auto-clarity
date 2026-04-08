IP_FLWSHT_MEAS = {
    "name": "IP_FLWSHT_MEAS",
    "purpose": "Flowsheet measurement values (vitals, nursing observations)",
    "grain": "One row per measurement",
    "primary_key": ["FSD_ID", "FLO_MEAS_ID"],
    "foreign_keys": [
        {"column": "FSD_ID", "references": {"table": "IP_FLWSHT_REC", "column": "FSD_ID"}},
    ],
    "columns": [
        {"name": "FSD_ID",              "type": "NUMERIC(18)",  "nullable": False, "key": "FK/PK", "description": "Flowsheet data ID"},
        {"name": "FLO_MEAS_ID",         "type": "NUMERIC(18)",  "nullable": False, "key": "PK",    "description": "Measurement unique ID"},
        {"name": "PAT_ID",              "type": "VARCHAR(18)",  "nullable": False, "key": "",      "description": "Patient identifier"},
        {"name": "PAT_ENC_CSN_ID",      "type": "NUMERIC(18)",  "nullable": False, "key": "",      "description": "Encounter CSN"},
        {"name": "FLO_ITEM_ID",         "type": "NUMERIC(18)",  "nullable": True,  "key": "",      "description": "Flowsheet item identifier"},
        {"name": "FLO_ITEM_NAME",       "type": "VARCHAR(200)", "nullable": True,  "key": "",      "description": "Item display name (e.g., Heart Rate, SpO2)"},
        {"name": "MEAS_VALUE",          "type": "VARCHAR(500)", "nullable": True,  "key": "",      "description": "Measurement value (string)"},
        {"name": "MEAS_NUM",            "type": "FLOAT",        "nullable": True,  "key": "",      "description": "Numeric measurement value"},
        {"name": "MEAS_UNIT",           "type": "VARCHAR(50)",  "nullable": True,  "key": "",      "description": "Unit of measure"},
        {"name": "FLO_CNCT_DATE_REAL",  "type": "FLOAT",        "nullable": True,  "key": "",      "description": "Serial contact date"},
        {"name": "RECORDED_TIME",       "type": "DATETIME",     "nullable": True,  "key": "",      "description": "Recording timestamp"},
        {"name": "MEAS_LOCATION",       "type": "VARCHAR(100)", "nullable": True,  "key": "",      "description": "Body location"},
        {"name": "RECORDED_USER_ID",    "type": "VARCHAR(18)",  "nullable": True,  "key": "",      "description": "Recording user ID"},
    ],
    "generation_hints": {
        "rows_per": "3-8 per flowsheet record (typical vital signs set)",
        "notes": "Use realistic vital sign ranges: HR 40-200, SBP 60-250, SpO2 50-100, Temp 95-106°F.",
    },
}
