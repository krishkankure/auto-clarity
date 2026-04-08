"""
CLI entry point for clarity-synth.

Usage:
    clarity-synth generate --prompt "..." [options]
"""
import sys

import click
from rich.console import Console

from .config import resolve_config
from .cost_estimator import COST_GUARD_THRESHOLD_USD, estimate_total_cost
from .orchestrator import Orchestrator

console = Console()


@click.group()
@click.version_option("0.1.0", prog_name="clarity-synth")
def main() -> None:
    """Generate synthetic Epic Clarity PSV data via Claude API."""


@main.command()
@click.option("--prompt", required=True, help="Natural-language scenario description")
@click.option("--patients", default=5, show_default=True, help="Number of patients to generate")
@click.option("--output", default="./clarity_output", show_default=True, help="Output directory")
@click.option("--api-key", default=None, help="Anthropic API key (or set ANTHROPIC_API_KEY)")
@click.option(
    "--model", default="claude-sonnet-4-20250514", show_default=True, help="Claude model to use"
)
@click.option(
    "--encounters-per-patient", default=3, show_default=True, help="Avg encounters per patient"
)
@click.option(
    "--include-notes/--no-include-notes",
    default=True,
    show_default=True,
    help="Generate clinical note text",
)
@click.option("--seed", default=None, type=int, help="Reproducibility seed")
@click.option("--verbose", is_flag=True, default=False, help="Print per-table generation progress")
@click.option(
    "--yes",
    "-y",
    is_flag=True,
    default=False,
    help=f"Skip cost confirmation (auto-yes above ${COST_GUARD_THRESHOLD_USD:.0f})",
)
def generate(
    prompt: str,
    patients: int,
    output: str,
    api_key: str | None,
    model: str,
    encounters_per_patient: int,
    include_notes: bool,
    seed: int | None,
    verbose: bool,
    yes: bool,
) -> None:
    """Generate a folder of synthetic Clarity PSV files."""
    try:
        config = resolve_config(
            {
                "prompt": prompt,
                "patients": patients,
                "output": output,
                "api_key": api_key,
                "model": model,
                "encounters_per_patient": encounters_per_patient,
                "include_notes": include_notes,
                "seed": seed,
                "verbose": verbose,
                "yes": yes,
            }
        )

        console.print("\n[bold blue]🏥 clarity-synth v0.1.0[/bold blue]\n")
        console.print(f"  [dim]Scenario:    {config['prompt']}[/dim]")
        console.print(f"  [dim]Patients:    {config['patients']}[/dim]")
        console.print(f"  [dim]Enc/patient: {config['encounters_per_patient']}[/dim]")
        console.print(f"  [dim]Model:       {config['model']}[/dim]")
        console.print(f"  [dim]Output:      {config['output']}[/dim]")

        # ── Cost guard ─────────────────────────────────────────────────────────
        cost_info = estimate_total_cost(config)
        console.print(
            f"  [dim]Est. cost:   ~${cost_info['estimated_cost_usd']:.3f} "
            f"({cost_info['estimated_rows']} rows, "
            f"{cost_info['num_batches']} batch(es))[/dim]\n"
        )

        if (
            cost_info["estimated_cost_usd"] > COST_GUARD_THRESHOLD_USD
            and not config["yes"]
        ):
            if not click.confirm(
                f"Estimated cost ${cost_info['estimated_cost_usd']:.2f} exceeds "
                f"${COST_GUARD_THRESHOLD_USD:.0f}. Continue?"
            ):
                console.print("[yellow]Aborted.[/yellow]")
                sys.exit(0)

        orchestrator = Orchestrator(config)
        result = orchestrator.run()

        console.print("\n[bold green]✅ Generation complete![/bold green]\n")
        console.print(f"  [dim]Tables:      {result['tables_generated']}[/dim]")
        console.print(f"  [dim]Total rows:  {result['total_rows']}[/dim]")
        console.print(f"  [dim]API calls:   {result['api_calls']}[/dim]")
        console.print(f"  [dim]Output:      {config['output']}[/dim]\n")

        if result["warnings"]:
            console.print(
                f"  [yellow]⚠ {len(result['warnings'])} warning(s) — see _manifest.json[/yellow]\n"
            )

    except (ValueError, Exception) as err:
        console.print(f"\n[bold red]❌ {err}[/bold red]\n")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)
