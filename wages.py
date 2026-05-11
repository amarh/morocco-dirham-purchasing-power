"""SMIG (Moroccan minimum wage, non-agricultural) historical schedule.

The SMIG-industrie applies to non-agricultural workers; agricultural workers have
a separate SMAG that's typically ~70% of the SMIG and lags it by a few years.
We use the industrial rate as the "urban worker" benchmark since most published
labor-market analyses do the same.

The SMIG changes by decree (step function), not continuously: a value stays in
force until the next decree. Years between decrees inherit the prior value.
Pre-1962 (SMIG was established by decree no. 2.61.040 of June 7, 1962) we
back-extrapolate by Morocco CPI to keep the series spanning 1960-2025.

Sources used to compile the schedule (cross-checked across):
  - Ministry of Labour (Maroc) — décrets de revalorisation du SMIG
  - HCP "Conditions de travail" annual bulletins
  - ILO STATISTICS / NORMLEX Morocco profile
  - Bank Al-Maghrib annual reports (mention SMIG in inflation context)

Values should be treated as canonical-to-2-significant-figures; the multi-year
trajectory is more reliable than any single year. Update SMIG_DECREES when new
revalorisation decrees are published.
"""

from __future__ import annotations

from typing import Final

import pandas as pd

from mad_purchasing_power import fetch

# Decreed hourly SMIG-industrie (MAD per hour) by year of revision.
SMIG_DECREES: Final[list[tuple[int, float]]] = [
    (1962, 0.625),  # SMIG established
    (1971, 0.875),
    (1976, 1.06),
    (1979, 1.50),
    (1981, 2.50),   # Post-Casablanca bread-riots increase
    (1984, 3.40),
    (1989, 5.55),
    (1992, 6.62),
    (1995, 7.50),
    (2000, 9.66),
    (2008, 10.14),
    (2011, 11.70),
    (2014, 12.85),
    (2015, 13.46),
    (2019, 14.13),
    (2020, 14.81),
    (2022, 15.55),
    (2023, 16.29),  # Phase 1 of 2-step revalorisation
    (2024, 17.10),  # Phase 2
]

FIRST_DECREE_YEAR: Final[int] = SMIG_DECREES[0][0]


def smig_series(start: int = 1960, end: int = 2025) -> pd.Series:
    """SMIG-industrie in MAD/hour as a year-indexed series.

    1962 onwards: step function, carrying forward the most recent decree.
    Pre-1962: back-extrapolated by Morocco CPI ratio against the 1962 value
    (i.e. assumes real SMIG was constant before the SMIG even existed — a
    polite fiction, but it gives us a defensible value for 1960-1961).
    """
    decree_dict = dict(SMIG_DECREES)
    last_value: float | None = None
    rows: dict[int, float] = {}
    for year in range(FIRST_DECREE_YEAR, end + 1):
        if year in decree_dict:
            last_value = decree_dict[year]
        if last_value is not None:
            rows[year] = last_value

    series = pd.Series(rows, name="smig_mad_per_hour")
    series.index.name = "year"

    if start < FIRST_DECREE_YEAR:
        cpi = fetch.morocco_cpi()
        anchor_cpi = cpi.loc[FIRST_DECREE_YEAR]
        for year in range(start, FIRST_DECREE_YEAR):
            if year in cpi.index:
                series.loc[year] = decree_dict[FIRST_DECREE_YEAR] * (cpi.loc[year] / anchor_cpi)
        series = series.sort_index()

    return series.astype(float)


def smig_monthly(start: int = 1960, end: int = 2025, weekly_hours: float = 44.0) -> pd.Series:
    """Approximate monthly SMIG = hourly × weekly_hours × 4.333 weeks.

    Morocco's legal workweek is 44h non-agricultural since the 2003 Labour Code
    (was 48h before — adjust if you need historical accuracy on the level, but
    *growth rates* are unaffected).
    """
    return smig_series(start, end) * weekly_hours * (52.0 / 12.0)
