ALLERGY = {
    "name": "ALLERGY",
    "purpose": "Structured allergy/intolerance records",
    "grain": "One row per allergy",
    "primary_key": ["ALLERGY_ID"],
    "foreign_keys": [
        {"column": "PAT_ID", "references": {"table": "PATIENT", "column": "PAT_ID"}},
    ],
    "columns": [
        {"name": "ALLERGY_ID",    "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Unique allergy identifier"},
        {"name": "PAT_ID",        "type": "VARCHAR(18)",  "nullable": False, "key": "FK", "description": "Patient identifier"},
        {"name": "ALLERGEN",      "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Allergen name/description"},
        {"name": "REACTION",      "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Reaction description"},
        {"name": "SEVERITY_C",    "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Severity category"},
        {"name": "STATUS_C",      "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Status (1=Active, 2=Inactive, 3=Deleted)"},
        {"name": "RECORDED_DATE", "type": "DATE",         "nullable": True,  "key": "",   "description": "Date recorded"},
    ],
    "generation_hints": {
        "rows_per": "0-4 per patient (some patients have NKDA)",
        "notes": "Not every patient has allergies. Common allergens: Penicillin, Sulfa, Aspirin, Latex, Codeine, Morphine, Contrast dye.",
    },
}
