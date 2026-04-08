"""
PSV Writer — serializes row objects to pipe-separated value files.

Format rules:
  - Delimiter: | (pipe)
  - First row: column headers matching schema registry names exactly
  - Quoting: values containing | or newlines are double-quoted; embedded " → ""
  - NULL: empty string between delimiters (value1||value3)
  - Encoding: UTF-8 without BOM
  - Line endings: LF (Unix-style)
"""
from __future__ import annotations

import os

from .schema import get_column_names


def _escape_field(value) -> str:
    """Escape a single field value for PSV output."""
    if value is None or value == "":
        return ""
    s = str(value)
    if "|" in s or "\n" in s or "\r" in s or '"' in s:
        return '"' + s.replace('"', '""') + '"'
    return s


def serialize_to_psv(table_name: str, rows: list[dict]) -> str:
    """
    Serialize an array of row dicts to a PSV string.

    The column order is derived from the schema registry.
    """
    columns = get_column_names(table_name)
    header = "|".join(columns)
    data_lines = ["|".join(_escape_field(row.get(col)) for col in columns) for row in rows]
    return "\n".join([header, *data_lines]) + "\n"


def write_psv_file(
    output_dir: str,
    table_name: str,
    rows: list[dict],
    *,
    append: bool = False,
) -> str:
    """
    Write (or append) a PSV file for a table.

    Returns the path to the written file.
    """
    file_path = os.path.join(output_dir, f"{table_name}.psv")

    if append and os.path.exists(file_path):
        # Append mode: skip header, just add data rows
        columns = get_column_names(table_name)
        content = (
            "\n".join("|".join(_escape_field(row.get(col)) for col in columns) for row in rows)
            + "\n"
        )
        with open(file_path, "a", encoding="utf-8", newline="\n") as f:
            f.write(content)
    else:
        content = serialize_to_psv(table_name, rows)
        with open(file_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)

    return file_path


def ensure_output_dir(output_dir: str) -> None:
    """Ensure the output directory exists."""
    os.makedirs(output_dir, exist_ok=True)
