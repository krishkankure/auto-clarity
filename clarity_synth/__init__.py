"""
clarity-synth public API

Exposes core components for programmatic use.
Most users will use the CLI (clarity-synth generate ...) but these
exports enable embedding clarity-synth in other tools.
"""

from .orchestrator import Orchestrator
from .generator import Generator
from .id_registry import IdRegistry
from .config import resolve_config
from .writer import write_psv_file, serialize_to_psv, ensure_output_dir
from .prompts.builder import build_prompt, estimate_row_count
from .prompts.system import SYSTEM_PROMPT
from .schema import (
    TABLES,
    GENERATION_PHASES,
    get_generation_order,
    get_column_names,
    get_schema,
    get_all_table_names,
)

__all__ = [
    "Orchestrator",
    "Generator",
    "IdRegistry",
    "resolve_config",
    "write_psv_file",
    "serialize_to_psv",
    "ensure_output_dir",
    "build_prompt",
    "estimate_row_count",
    "SYSTEM_PROMPT",
    "TABLES",
    "GENERATION_PHASES",
    "get_generation_order",
    "get_column_names",
    "get_schema",
    "get_all_table_names",
]
