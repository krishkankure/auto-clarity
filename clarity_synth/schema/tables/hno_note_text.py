HNO_NOTE_TEXT = {
    "name": "HNO_NOTE_TEXT",
    "purpose": "Raw note body storage — primary unstructured text for LLM extraction",
    "grain": "One or more rows per note",
    "primary_key": ["NOTE_ID", "LINE"],
    "foreign_keys": [
        {"column": "NOTE_ID", "references": {"table": "HNO_INFO", "column": "NOTE_ID"}},
    ],
    "columns": [
        {"name": "NOTE_ID",         "type": "VARCHAR(18)", "nullable": False, "key": "FK/PK", "description": "Note identifier"},
        {"name": "LINE",            "type": "INTEGER",     "nullable": False, "key": "PK",    "description": "Text chunk line number"},
        {"name": "NOTE_TEXT",       "type": "TEXT",        "nullable": True,  "key": "",      "description": "Raw note body text"},
        {"name": "NOTE_TEXT_CLEAN", "type": "TEXT",        "nullable": True,  "key": "",      "description": "Cleaned/normalized text"},
        {"name": "NOTE_CHAR_COUNT", "type": "INTEGER",     "nullable": True,  "key": "",      "description": "Character count"},
    ],
    "generation_hints": {
        "rows_per": "1 per note (single chunk for simplicity)",
        "notes": "Store as single TEXT field per note. Note text should mention conditions, medications, and findings reflected in structured tables.",
    },
}
