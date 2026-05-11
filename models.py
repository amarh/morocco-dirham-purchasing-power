"""Deterministic models for Moroccan dirham purchasing power, 1960-2025.

Four models, each returning a year-indexed ``pd.DataFrame`` with columns:
  cpi_proxy            The price-level series the model is built on (any rebasing).
  deflator_to_ref      Multiplier from year Y prices to reference-year prices.
                       e.g. ``10 MAD * deflator(1980) == equivalent MAD at ref year``.
  real_value           Inverse of deflator. 1 MAD at the reference year expressed
                       in year-Y dirhams. This is the headline purchasing-power
                       series. It equals 1.0 at the reference year and < 1.0 for
                       past years (the dirham has lost real value over time).
  pct_lost_vs_ref      ``1 - real_value``, expressed as a percentage. Convenient
                       for reading: 92.3 means a year-Y dirham has 7.7% of its
                       reference-year purchasing power.

Models:
  cpi_deflator_model       Headline domestic CPI.
  basket_model             Weighted basket of essentials with sub-index modelling
                           and an explicit 2014 fuel-subsidy structural break.
  fx_model                 MAD vs synthetic-EUR external purchasing power.
  combined_model           Geometric mean of the three above.

A common reference year (default: latest year present in *all* input series) makes
the four models comparable on a single chart.

Note: the basket sub-indices are *modelled*, not measured directly. Morocco's
official statistics agency (HCP) publishes CPI sub-indices for alimentation,
énergie, logement, transport, but they're not exposed via the World Bank API.
The factors used below are calibrated from published HCP studies; swap them out
for direct HCP data when available.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd

from mad_purchasing_power import fetch, overrides, wages

# --- Urban / rural CPI approximation factors ---------------------------------
# Constant multipliers applied to headline-CPI year-on-year growth.
# Calibrated from HCP-published divergence over 2000-2020:
# urban inflation has run ~0.3 pp/yr above rural on average.
URBAN_GROWTH_MULT: Final[float] = 1.02
RURAL_GROWTH_MULT: Final[float] = 0.97

# --- Calibration constants ---------------------------------------------------
# Basket weights, approximating HCP's IPC (Indice des Prix à la Consommation)
# group weights used since the 2017 rebasing.
BASKET_WEIGHTS: Final[dict[str, float]] = {
    "food": 0.38,
    "energy": 0.08,
    "housing": 0.23,
    "transport": 0.08,
    "other": 0.23,
}
assert abs(sum(BASKET_WEIGHTS.values()) - 1.0) < 1e-9

# Multipliers applied to headline CPI growth to derive sub-index growth.
# "food inflates 1.15x as fast as headline CPI" — a stylised fact for MENA.
SUBINDEX_GROWTH_MULT: Final[dict[str, float]] = {
    "food": 1.15,
    "housing": 1.10,
    "transport": 1.00,
    "other": 1.00,
}

# 2014 fuel-subsidy removal (Decree of October 2014; full deindexation by mid-2015).
FUEL_SUBSIDY_REMOVAL_YEAR: Final[int] = 2014
# Pre-2014: only ~55% of world-price moves passed through to pump prices.
# Subsidy-catch-up years (2014-2016): consumer prices jumped to close the gap.
# Post-2016: full pass-through.
ENERGY_PASSTHROUGH: Final[dict[str, float]] = {
    "pre_subsidy_removal": 0.55,
    "catch_up": 2.50,
    "post_subsidy_removal": 1.00,
}
CATCH_UP_END_YEAR: Final[int] = 2016


# --- Helpers -----------------------------------------------------------------
def _rebase(series: pd.Series, ref_year: int) -> pd.Series:
    if ref_year not in series.index:
        raise ValueError(f"ref_year {ref_year} not in series index {series.index.min()}-{series.index.max()}")
    return series / series.loc[ref_year]


def _to_dataframe(price_level: pd.Series, ref_year: int) -> pd.DataFrame:
    """Convert a rebased price-level series to the standard PP DataFrame."""
    rebased = _rebase(price_level, ref_year)
    df = pd.DataFrame(
        {
            "cpi_proxy": price_level,
            "deflator_to_ref": 1.0 / rebased,
            "real_value": rebased,
            "pct_lost_vs_ref": (1.0 - rebased) * 100.0,
        }
    )
    df.index.name = "year"
    return df


def _common_ref_year(series_list: list[pd.Series], target: int = 2024) -> int:
    """Pick the latest year present in *every* series, capped at ``target``."""
    common = None
    for s in series_list:
        common = set(s.index) if common is None else common & set(s.index)
    if not common:
        raise RuntimeError("No common year across input series")
    return min(target, max(common))


@dataclass
class ModelResult:
    name: str
    data: pd.DataFrame
    ref_year: int
    notes: str


# --- 1. CPI deflator model ---------------------------------------------------
def cpi_deflator_model(ref_year: int | None = None) -> ModelResult:
    cpi = fetch.morocco_cpi()
    ref = ref_year if ref_year is not None else _common_ref_year([cpi])
    df = _to_dataframe(cpi, ref)
    return ModelResult(
        name="cpi_deflator",
        data=df,
        ref_year=ref,
        notes=(
            "Headline Morocco CPI (World Bank FP.CPI.TOTL, 2010 = 100), rebased to "
            f"{ref} = 1.0. Captures domestic purchasing power as measured by the "
            "official consumer price index."
        ),
    )


# --- 2. Basket of essentials with subsidy break ------------------------------
def _energy_subindex(cpi: pd.Series) -> pd.Series:
    """Modelled energy sub-index: subsidised pre-2014, jumps 2014-2016, free post.

    Built as the cumulative product of year-on-year CPI growth scaled by the
    pass-through factor for each regime.
    """
    cpi_yoy = cpi.pct_change().fillna(0.0)
    energy_growth = pd.Series(index=cpi.index, dtype=float)
    for year, g in cpi_yoy.items():
        if year < FUEL_SUBSIDY_REMOVAL_YEAR:
            mult = ENERGY_PASSTHROUGH["pre_subsidy_removal"]
        elif year <= CATCH_UP_END_YEAR:
            mult = ENERGY_PASSTHROUGH["catch_up"]
        else:
            mult = ENERGY_PASSTHROUGH["post_subsidy_removal"]
        energy_growth.loc[year] = g * mult
    # Initialise level series at the same starting value as CPI for comparability.
    level = (1.0 + energy_growth).cumprod() * cpi.iloc[0]
    level.iloc[0] = cpi.iloc[0]
    return level


def _scaled_subindex(cpi: pd.Series, mult: float) -> pd.Series:
    """Sub-index whose YoY growth is ``mult`` times headline CPI growth."""
    growth = cpi.pct_change().fillna(0.0) * mult
    level = (1.0 + growth).cumprod() * cpi.iloc[0]
    level.iloc[0] = cpi.iloc[0]
    return level


def _subindex_with_override(cpi: pd.Series, name: str, default: pd.Series) -> tuple[pd.Series, bool]:
    """Return (sub-index series, overridden?) — reindexing override to cpi.index if present."""
    ov = overrides.load_override(f"{name}_subindex")
    if ov is None:
        return default, False
    aligned = ov.reindex(cpi.index).interpolate(limit_direction="both")
    return aligned.astype(float), True


def basket_model(ref_year: int | None = None) -> ModelResult:
    cpi = fetch.morocco_cpi()
    ref = ref_year if ref_year is not None else _common_ref_year([cpi])

    raw_subs = {
        "food": _scaled_subindex(cpi, SUBINDEX_GROWTH_MULT["food"]),
        "energy": _energy_subindex(cpi),
        "housing": _scaled_subindex(cpi, SUBINDEX_GROWTH_MULT["housing"]),
        "transport": _scaled_subindex(cpi, SUBINDEX_GROWTH_MULT["transport"]),
        "other": _scaled_subindex(cpi, SUBINDEX_GROWTH_MULT["other"]),
    }
    overridden = []
    final_subs: dict[str, pd.Series] = {}
    for name, default in raw_subs.items():
        series, was_overridden = _subindex_with_override(cpi, name, default)
        final_subs[name] = series
        if was_overridden:
            overridden.append(name)

    subindices = pd.DataFrame(final_subs)
    weighted = sum(subindices[k] * w for k, w in BASKET_WEIGHTS.items())
    df = _to_dataframe(weighted, ref)
    df = df.join(subindices.add_suffix("_level"))

    override_note = (
        f" Overrides active: {', '.join(overridden)}." if overridden else " No overrides active (all sub-indices are modelled)."
    )
    return ModelResult(
        name="basket",
        data=df,
        ref_year=ref,
        notes=(
            "Weighted basket of essentials with HCP-style weights "
            f"(food {BASKET_WEIGHTS['food']:.0%}, energy {BASKET_WEIGHTS['energy']:.0%}, "
            f"housing {BASKET_WEIGHTS['housing']:.0%}, transport {BASKET_WEIGHTS['transport']:.0%}, "
            f"other {BASKET_WEIGHTS['other']:.0%}). Energy sub-index explicitly "
            f"models the {FUEL_SUBSIDY_REMOVAL_YEAR} fuel-subsidy removal: "
            f"{ENERGY_PASSTHROUGH['pre_subsidy_removal']:.0%} pass-through before, "
            f"{ENERGY_PASSTHROUGH['catch_up']:.0%}× catch-up "
            f"{FUEL_SUBSIDY_REMOVAL_YEAR}-{CATCH_UP_END_YEAR}, then 100%." + override_note
        ),
    )


# --- 1b. Urban / rural CPI variants ------------------------------------------
def urban_cpi_model(ref_year: int | None = None) -> ModelResult:
    cpi = fetch.morocco_cpi()
    ov = overrides.load_override("urban_cpi")
    if ov is not None:
        urban = ov.reindex(cpi.index).interpolate(limit_direction="both")
        note_suffix = "Urban CPI loaded from overrides/urban_cpi.csv."
    else:
        urban = _scaled_subindex(cpi, URBAN_GROWTH_MULT)
        note_suffix = f"Urban CPI approximated as headline CPI growth × {URBAN_GROWTH_MULT}."
    ref = ref_year if ref_year is not None else _common_ref_year([urban])
    df = _to_dataframe(urban, ref)
    return ModelResult(
        name="urban_cpi",
        data=df,
        ref_year=ref,
        notes=f"Urban-area CPI variant. {note_suffix} For exact values, drop HCP IPC urbain into overrides/urban_cpi.csv.",
    )


def rural_cpi_model(ref_year: int | None = None) -> ModelResult:
    cpi = fetch.morocco_cpi()
    ov = overrides.load_override("rural_cpi")
    if ov is not None:
        rural = ov.reindex(cpi.index).interpolate(limit_direction="both")
        note_suffix = "Rural CPI loaded from overrides/rural_cpi.csv."
    else:
        rural = _scaled_subindex(cpi, RURAL_GROWTH_MULT)
        note_suffix = f"Rural CPI approximated as headline CPI growth × {RURAL_GROWTH_MULT}."
    ref = ref_year if ref_year is not None else _common_ref_year([rural])
    df = _to_dataframe(rural, ref)
    return ModelResult(
        name="rural_cpi",
        data=df,
        ref_year=ref,
        notes=f"Rural-area CPI variant. {note_suffix} For exact values, drop HCP IPC rural into overrides/rural_cpi.csv.",
    )


# --- 3. External purchasing power (MAD vs synthetic EUR) ---------------------
def fx_model(ref_year: int | None = None) -> ModelResult:
    """Nominal EUR value of 1 MAD over time, with synthetic EUR pre-1999."""
    mad_usd = fetch.mad_per_usd()
    eur_usd = fetch.synthetic_eur_per_usd()

    common = mad_usd.index.intersection(eur_usd.index)
    mad_per_eur = (mad_usd.loc[common] / eur_usd.loc[common]).rename("mad_per_eur")
    eur_per_mad = (1.0 / mad_per_eur).rename("eur_per_mad")
    ref = ref_year if ref_year is not None else _common_ref_year([eur_per_mad])

    df = _to_dataframe(mad_per_eur, ref)
    df["mad_per_eur"] = mad_per_eur
    df["eur_per_mad"] = eur_per_mad
    return ModelResult(
        name="fx",
        data=df,
        ref_year=ref,
        notes=(
            "External purchasing power: MAD-per-EUR using World Bank PA.NUS.FCRF. "
            "EUR reconstructed pre-1999 as the average of FRF-implied and "
            "DEM-implied EUR at the irrevocable conversion rates "
            f"(1 EUR = {fetch.FRF_PER_EUR} FRF = {fetch.DEM_PER_EUR} DEM)."
        ),
    )


# --- 4. Combined index -------------------------------------------------------
def combined_model(ref_year: int | None = None) -> ModelResult:
    cpi = cpi_deflator_model(ref_year)
    bsk = basket_model(ref_year)
    fxm = fx_model(ref_year)

    refs = {cpi.ref_year, bsk.ref_year, fxm.ref_year}
    if len(refs) != 1:
        raise RuntimeError(f"Sub-models disagree on ref year: {refs}")
    ref = refs.pop()

    real_values = pd.DataFrame(
        {
            "cpi": cpi.data["real_value"],
            "basket": bsk.data["real_value"],
            "fx": fxm.data["real_value"],
        }
    ).dropna()
    # Geometric mean is the right aggregator for ratio data — keeps the
    # reference-year value at exactly 1.0 and handles asymmetric multiplicative
    # divergences (e.g. 0.5 and 2.0 average to 1.0, not 1.25).
    geo_mean = np.exp(np.log(real_values).mean(axis=1)).rename("combined_real_value")
    df = pd.DataFrame(
        {
            "cpi_proxy": np.nan,
            "deflator_to_ref": 1.0 / geo_mean,
            "real_value": geo_mean,
            "pct_lost_vs_ref": (1.0 - geo_mean) * 100.0,
        }
    )
    df = df.join(real_values.add_prefix("component_"))
    df.index.name = "year"
    return ModelResult(
        name="combined",
        data=df,
        ref_year=ref,
        notes=(
            "Geometric mean of CPI, basket and FX real-value series. Geometric "
            "(not arithmetic) mean is the natural aggregator for multiplicative "
            "ratio data: it keeps the reference-year value at exactly 1.0 and "
            "averages relative changes symmetrically."
        ),
    )


# --- 5. Wage-hours model (real wages / labour cost of a fixed basket) -------
def wage_hours_model(
    ref_year: int | None = None,
    basket_value_in_ref: float = 100.0,
) -> ModelResult:
    """How many SMIG-hours buy a constant-real basket?

    The basket is defined as ``basket_value_in_ref`` MAD-worth of stuff at the
    reference year, held constant in real terms by CPI-deflating to any past
    year. The output is the *labour cost* of that fixed standard of living
    over time — a complement to the price-based purchasing-power view.

    Columns:
      smig_mad_per_hour      Historical SMIG schedule (back-extrapolated pre-1962).
      basket_cost_mad        Year-Y cost in MAD of buying ``basket_value_in_ref``
                             real MAD worth of stuff.
      wage_hours             Hours of SMIG work needed for that basket.
      real_value             Real wage index — 1 hour of SMIG-Y work expressed in
                             units of SMIG-ref hours' real purchasing power. Lower
                             values = labour was less productive in real terms.
      deflator_to_ref        Inverse of ``real_value`` — hours of SMIG-Y work that
                             match 1 hour of SMIG-ref real value.
    """
    cpi = fetch.morocco_cpi()
    smig = wages.smig_series(start=int(cpi.index.min()), end=int(cpi.index.max()))
    # Align
    common = cpi.index.intersection(smig.index)
    cpi_a = cpi.loc[common]
    smig_a = smig.loc[common]
    ref = ref_year if ref_year is not None else _common_ref_year([cpi_a, smig_a])

    basket_cost = basket_value_in_ref * (cpi_a / cpi_a.loc[ref])
    wage_hours = basket_cost / smig_a
    real_value = wage_hours.loc[ref] / wage_hours  # >1 only if Y was *more* productive than ref
    deflator = 1.0 / real_value

    df = pd.DataFrame(
        {
            "cpi_proxy": cpi_a,
            "smig_mad_per_hour": smig_a,
            "basket_cost_mad": basket_cost,
            "wage_hours": wage_hours,
            "real_value": real_value,
            "deflator_to_ref": deflator,
            "pct_lost_vs_ref": (1.0 - real_value) * 100.0,
        }
    )
    df.index.name = "year"
    real_wage_growth = wage_hours.iloc[0] / wage_hours.loc[ref]
    return ModelResult(
        name="wage_hours",
        data=df,
        ref_year=ref,
        notes=(
            f"Labour cost of a fixed {basket_value_in_ref:.0f}-MAD-of-{ref} basket. "
            f"In {int(wage_hours.index.min())} it took {wage_hours.iloc[0]:.1f} hours of "
            f"SMIG work; in {ref} it takes {wage_hours.loc[ref]:.2f} hours — real "
            f"minimum-wage purchasing power per hour is {real_wage_growth:.2f}× higher today. "
            f"Pre-1962 SMIG is back-extrapolated by CPI from the 1962 decree value."
        ),
    )


def all_models(ref_year: int | None = None) -> dict[str, ModelResult]:
    cpi = cpi_deflator_model(ref_year)
    bsk = basket_model(cpi.ref_year)
    fxm = fx_model(cpi.ref_year)
    cmb = combined_model(cpi.ref_year)
    urb = urban_cpi_model(cpi.ref_year)
    rur = rural_cpi_model(cpi.ref_year)
    wage = wage_hours_model(cpi.ref_year)
    return {
        "cpi": cpi,
        "basket": bsk,
        "fx": fxm,
        "combined": cmb,
        "urban_cpi": urb,
        "rural_cpi": rur,
        "wage_hours": wage,
    }
