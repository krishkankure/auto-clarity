import getpass
import os

from dotenv import load_dotenv

load_dotenv()


def resolve_config(opts: dict) -> dict:
    """
    Resolve CLI flags, env vars, and defaults into a unified config dict.

    API key resolution order: --api-key flag → ANTHROPIC_API_KEY env → interactive prompt.
    The key is never persisted to disk.
    """
    api_key = opts.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")

    if not api_key:
        api_key = getpass.getpass("Enter your Anthropic API key: ").strip()
        if not api_key:
            raise ValueError(
                "API key is required. Pass --api-key, set ANTHROPIC_API_KEY env var, "
                "or enter interactively."
            )

    if not api_key.startswith("sk-ant-"):
        raise ValueError(
            "Invalid API key format. Anthropic API keys start with 'sk-ant-'."
        )

    patients = int(opts.get("patients", 5))
    if not (1 <= patients <= 200):
        raise ValueError("--patients must be between 1 and 200.")

    encounters_per_patient = int(opts.get("encounters_per_patient", 3))
    if not (1 <= encounters_per_patient <= 20):
        raise ValueError("--encounters-per-patient must be between 1 and 20.")

    seed = opts.get("seed")

    return {
        "api_key": api_key,
        "prompt": opts["prompt"],
        "patients": patients,
        "encounters_per_patient": encounters_per_patient,
        "output": opts.get("output", "./clarity_output"),
        "model": opts.get("model", "claude-sonnet-4-20250514"),
        "include_notes": opts.get("include_notes", True),
        "seed": int(seed) if seed is not None else None,
        "verbose": opts.get("verbose", False),
        "yes": opts.get("yes", False),
    }
