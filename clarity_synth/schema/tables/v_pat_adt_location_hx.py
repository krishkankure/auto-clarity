V_PAT_ADT_LOCATION_HX = {
    "name": "V_PAT_ADT_LOCATION_HX",
    "purpose": "Patient ADT/location transfer history",
    "grain": "One row per location segment",
    "primary_key": ["EVENT_ID"],
    "foreign_keys": [
        {"column": "PAT_ID",         "references": {"table": "PATIENT", "column": "PAT_ID"}},
        {"column": "PAT_ENC_CSN_ID", "references": {"table": "PAT_ENC", "column": "PAT_ENC_CSN_ID"}},
    ],
    "columns": [
        {"name": "EVENT_ID",        "type": "NUMERIC(18)", "nullable": False, "key": "PK", "description": "Synthetic event identifier"},
        {"name": "PAT_ID",          "type": "VARCHAR(18)", "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "PAT_ENC_CSN_ID",  "type": "NUMERIC(18)", "nullable": False, "key": "FK", "description": "Encounter CSN"},
        {"name": "EFFECTIVE_START", "type": "DATETIME",    "nullable": False, "key": "",   "description": "Segment start time"},
        {"name": "EFFECTIVE_END",   "type": "DATETIME",    "nullable": True,  "key": "",   "description": "Segment end time"},
        {"name": "DEPARTMENT_ID",   "type": "NUMERIC(18)", "nullable": True,  "key": "",   "description": "Department ID"},
        {"name": "ROOM_ID",         "type": "VARCHAR(50)", "nullable": True,  "key": "",   "description": "Room identifier"},
        {"name": "BED_ID",          "type": "VARCHAR(50)", "nullable": True,  "key": "",   "description": "Bed identifier"},
        {"name": "LOC_STATUS_C",    "type": "INTEGER",     "nullable": True,  "key": "",   "description": "Location status category"},
        {"name": "TRANSFER_TYPE_C", "type": "INTEGER",     "nullable": True,  "key": "",   "description": "Transfer type category"},
    ],
    "generation_hints": {
        "rows_per": "1-4 per hospital encounter (admission, transfers, discharge)",
        "notes": "Only for hospital encounters. Segments should be contiguous: row N EFFECTIVE_END = row N+1 EFFECTIVE_START. Last segment EFFECTIVE_END = HOSP_DISCH_TIME.",
    },
}
