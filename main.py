"""Orchestrator: fetch -> model -> stochastic -> plots -> report.

Run as:
    python -m mad_purchasing_power
    python -m mad_purchasing_power --sims 5000 --seed 7
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from mad_purchasing_power import models, overrides, plotting, report, stochastic

PACKAGE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PACKAGE_DIR / "output"


def _ensure_output_dirs() -> dict[str, Path]:
    paths = {
        "root": OUTPUT_DIR,
        "png": OUTPUT_DIR / "png",
        "html": OUTPUT_DIR / "html",
        "csv": OUTPUT_DIR / "csv",
    }
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths


def _export_csv(deterministic: dict[str, models.ModelResult], stoch: stochastic.StochasticResult, csv_dir: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for name, result in deterministic.items():
        p = csv_dir / f"deterministic_{name}.csv"
        result.data.to_csv(p)
        paths[f"deterministic_{name}"] = p
    for name, df in stoch.bands.items():
        p = csv_dir / f"stochastic_{name}.csv"
        df.to_csv(p)
        paths[f"stochastic_{name}"] = p
    return paths


def run(n_sims: int = 2000, seed: int = 42, extrapolate_to: int = 2025) -> None:
    out = _ensure_output_dirs()
    overrides.write_example_overrides_readme()
    print("=" * 70)
    print(f"Moroccan dirham purchasing-power simulator ({n_sims} simulations)")
    print("=" * 70)

    t0 = time.time()
    print("\n[1/5] Fetching data and computing deterministic models...")
    deterministic = models.all_models()
    ref = next(iter(deterministic.values())).ref_year
    print(f"      ref year = {ref}, series spans {min(d.data.index.min() for d in deterministic.values())}-{max(d.data.index.max() for d in deterministic.values())}")

    print(f"\n[2/5] Running Monte Carlo ({n_sims} simulations)...")
    stoch = stochastic.simulate(n_sims=n_sims, seed=seed, extrapolate_to=extrapolate_to)
    print(f"      bands computed for {list(stoch.bands.keys())}")

    # Deterministic-only models for the comparison/comb chart (CPI, basket, FX, combined).
    core = {k: deterministic[k] for k in ("cpi", "basket", "fx", "combined")}

    print("\n[3/5] Generating matplotlib PNGs...")
    png_paths = {
        "comparison": plotting.plot_comparison(core, stoch, out["png"] / "comparison.png"),
        "deflator": plotting.plot_deflator(core, out["png"] / "deflator.png"),
        "basket_subs": plotting.plot_basket_subindices(deterministic["basket"], out["png"] / "basket_subindices.png"),
        "wage_hours": plotting.plot_wage_hours(deterministic["wage_hours"], out["png"] / "wage_hours.png"),
        "urban_rural": plotting.plot_urban_rural(
            deterministic["urban_cpi"],
            deterministic["rural_cpi"],
            deterministic["cpi"],
            out["png"] / "urban_rural.png",
        ),
    }
    for name in ("cpi", "basket", "fx", "combined"):
        png_paths[name] = plotting.plot_model_band(
            name, deterministic[name], stoch.bands[name], out["png"] / f"{name}.png"
        )
    for k, p in png_paths.items():
        print(f"      {k}: {p.relative_to(PACKAGE_DIR)}")

    print("\n[4/5] Building Plotly dashboard...")
    html_path = plotting.plotly_dashboard(core, stoch, out["html"] / "dashboard.html")
    print(f"      {html_path.relative_to(PACKAGE_DIR)}")

    print("\n[5/5] Exporting CSVs and writing markdown report...")
    csv_paths = _export_csv(deterministic, stoch, out["csv"])
    report_path = report.write_report(
        deterministic=deterministic,
        stochastic=stoch,
        # Paths are relative to the report's location (output/report.md).
        png_paths={k: Path("png") / v.name for k, v in png_paths.items()},
        html_path=Path("html") / html_path.name,
        csv_paths={k: Path("csv") / v.name for k, v in csv_paths.items()},
        out_path=out["root"] / "report.md",
    )
    print(f"      report: {report_path.relative_to(PACKAGE_DIR)}")
    print(f"      CSVs: {len(csv_paths)} files in {out['csv'].relative_to(PACKAGE_DIR)}")

    print(f"\nDone in {time.time() - t0:.1f}s. Open output/report.md or output/html/dashboard.html.")


def main() -> None:
    p = argparse.ArgumentParser(description="MAD purchasing-power simulator")
    p.add_argument("--sims", type=int, default=2000, help="Monte Carlo simulations (default 2000)")
    p.add_argument("--seed", type=int, default=42, help="RNG seed (default 42)")
    p.add_argument("--end-year", type=int, default=2025, help="Final year (extrapolated if past observed data, default 2025)")
    args = p.parse_args()
    run(n_sims=args.sims, seed=args.seed, extrapolate_to=args.end_year)


if __name__ == "__main__":
    main()
