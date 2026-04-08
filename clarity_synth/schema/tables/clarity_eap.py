CLARITY_EAP = {
    "name": "CLARITY_EAP",
    "purpose": "Procedure master dictionary (reference table)",
    "grain": "One row per procedure",
    "primary_key": ["PROC_ID"],
    "foreign_keys": [],
    "columns": [
        {"name": "PROC_ID",    "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Procedure master ID"},
        {"name": "PROC_CODE",  "type": "VARCHAR(20)",  "nullable": True,  "key": "",   "description": "CPT/procedure code"},
        {"name": "PROC_NAME",  "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Procedure display name"},
        {"name": "CATEGORY_C", "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Procedure category"},
        {"name": "ACTIVE_YN",  "type": "CHAR(1)",      "nullable": True,  "key": "",   "description": "Active flag"},
    ],
    "generation_hints": {
        "rows_per": "10-30 procedures relevant to the user's scenario",
        "notes": "Vocabulary/reference table. Generate procedures relevant to the clinical scenario (labs, imaging, surgeries). PROC_IDs are referenced by ORDER_PROC.",
    },
}
