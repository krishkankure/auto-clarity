IP_FLO_GP_DATA = {
    "name": "IP_FLO_GP_DATA",
    "purpose": "Flowsheet category/group metadata",
    "grain": "One row per group element",
    "primary_key": ["FLO_ITEM_ID", "LINE"],
    "foreign_keys": [
        {"column": "FLO_ITEM_ID", "references": {"table": "IP_FLWSHT_MEAS", "column": "FLO_ITEM_ID"}},
    ],
    "columns": [
        {"name": "FLO_ITEM_ID",  "type": "NUMERIC(18)",  "nullable": False, "key": "PK", "description": "Flowsheet item identifier"},
        {"name": "LINE",         "type": "INTEGER",      "nullable": False, "key": "PK", "description": "Line number"},
        {"name": "GROUP_NAME",   "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Category/group display name"},
        {"name": "GROUP_TYPE_C", "type": "INTEGER",      "nullable": True,  "key": "",   "description": "Group type category"},
        {"name": "DISP_NAME",    "type": "VARCHAR(200)", "nullable": True,  "key": "",   "description": "Display name override"},
    ],
    "generation_hints": {
        "rows_per": "1 per distinct FLO_ITEM_ID",
        "notes": "Replacement metadata for deprecated category fields in IP_FLWSHT_MEAS.",
    },
}
