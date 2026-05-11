"""CSV override loader for sub-indices.

If you have authoritative HCP data for any sub-index (food, energy, housing,
transport, urban CPI, rural CPI, ...), drop a CSV file into ``overrides/`` and
the relevant model will use it instead of the modelled proxy.

CSV format (no header required, but the first column must be year):

    year,value
    1960,9.94
    1961,10.12
    ...

The values represent an *index level* on whatever base you have (the model
rebases to the reference year, so the absolute base doesn't matter — only
relative changes do).

Supported override names:

  food_subindex         Replaces basket_model's modelled food sub-index
  energy_subindex       Replaces basket_model's modelled energy sub-index
  housing_subindex      Replaces basket_model's modelled housing sub-index
  transport_subindex    Replaces basket_model's modelled transport sub-index
  other_subindex        Replaces basket_model's modelled other sub-index
  urban_cpi             Replaces urban_cpi_model's approximation
  rural_cpi             Replaces rural_cpi_model's approximation

If a file is missing, the model silently falls back to its modelled proxy and
notes the override status in its ``notes`` field.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pandas as pd

PACKAGE_DIR: Final[Path] = Path(__file__).resolve().parent
OVERRIDES_DIR: Final[Path] = PACKAGE_DIR / "overrides"


def override_path(name: str) -> Path:
    return OVERRIDES_DIR / f"{name}.csv"


def has_override(name: str) -> bool:
    return override_path(name).exists()


def load_override(name: str) -> pd.Series | None:
    """Load an override CSV into a year-indexed float series, or None if absent."""
    path = override_path(name)
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if df.shape[1] < 2:
        raise ValueError(f"Override {path} must have at least 2 columns (year, value)")
    year_col, value_col = df.columns[0], df.columns[1]
    series = pd.Series(df[value_col].values, index=df[year_col].astype(int), name=name).astype(float)
    series.index.name = "year"
    return series.sort_index()


def write_example_overrides_readme() -> Path:
    """Drop a README into overrides/ so it's clear what goes there."""
    OVERRIDES_DIR.mkdir(parents=True, exist_ok=True)
    readme = OVERRIDES_DIR / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Sub-index overrides\n\n"
            "Drop CSV files here to override the modelled sub-indices with real data.\n\n"
            "Filename → which model picks it up:\n\n"
            "- `food_subindex.csv` → basket food sub-index\n"
            "- `energy_subindex.csv` → basket energy sub-index\n"
            "- `housing_subindex.csv` → basket housing sub-index\n"
            "- `transport_subindex.csv` → basket transport sub-index\n"
            "- `other_subindex.csv` → basket other sub-index\n"
            "- `urban_cpi.csv` → urban CPI variant\n"
            "- `rural_cpi.csv` → rural CPI variant\n\n"
            "CSV format: header row optional, first column = year, second column = index level.\n"
            "The level's absolute base doesn't matter — models rebase to their reference year.\n",
            encoding="utf-8",
        )
    return readme
