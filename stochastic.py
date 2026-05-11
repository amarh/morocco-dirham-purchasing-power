"""Monte Carlo uncertainty layer over the deterministic models.

For each simulation we resample the inputs that we *don't* know precisely and
recompute each model. P10/P50/P90 bands across simulations are the headline
output.

Uncertainty sources (calibrated, not measured — adjust if you have better priors):

  Pre-1968 CPI         Morocco's CPI series before HCP's modern methodology is
                       weaker. We multiply observed CPI by ``LogNormal(0, σ_y)``
                       where ``σ_y`` decays linearly from 0.15 in 1960 to 0.00 by
                       1968.

  Basket sub-index     Each growth multiplier (food, housing, transport, other)
  multipliers          is resampled from a truncated normal around its central
                       value with σ = 0.07 (or 0.05 for transport/other).

  Energy pass-through  Pre-2014 pass-through Normal(0.55, 0.10) truncated to
                       [0.20, 0.90]; catch-up Normal(2.50, 0.40) truncated to
                       [1.20, 4.00]; post Normal(1.00, 0.05) truncated to
                       [0.80, 1.20].

  Pre-1985 FX          Before trade liberalisation, parallel-market rates
                       diverged from official. We multiply observed MAD/USD by
                       ``LogNormal(0, σ_y)`` where ``σ_y`` decays from 0.05 in
                       1960 to 0.00 by 1990.

  Forward to 2025      One-year extrapolation per simulation: CPI growth drawn
                       from Normal(trailing-5y-mean, trailing-5y-std); FX
                       drawn similarly from MAD/USD and EUR/USD growth.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd

from mad_purchasing_power import fetch, models

# --- Calibration -------------------------------------------------------------
SIGMA_CPI_1960: Final[float] = 0.15
SIGMA_CPI_1968: Final[float] = 0.00
SIGMA_FX_1960: Final[float] = 0.05
SIGMA_FX_1990: Final[float] = 0.00

SUBINDEX_SIGMA: Final[dict[str, float]] = {
    "food": 0.07,
    "housing": 0.07,
    "transport": 0.05,
    "other": 0.05,
}

ENERGY_PASSTHROUGH_PRIOR: Final[dict[str, tuple[float, float, float, float]]] = {
    # (mean, std, lo, hi)
    "pre_subsidy_removal": (0.55, 0.10, 0.20, 0.90),
    "catch_up": (2.50, 0.40, 1.20, 4.00),
    "post_subsidy_removal": (1.00, 0.05, 0.80, 1.20),
}

EXTRAPOLATION_WINDOW: Final[int] = 5
QUANTILES: Final[tuple[float, float, float]] = (0.10, 0.50, 0.90)


# --- Helpers -----------------------------------------------------------------
def _sigma_curve(year: int, y_start: int, y_end: int, s_start: float, s_end: float) -> float:
    """Piecewise-linear σ schedule: ``s_start`` at ``y_start``, ``s_end`` at ``y_end``."""
    if year <= y_start:
        return s_start
    if year >= y_end:
        return s_end
    t = (year - y_start) / (y_end - y_start)
    return s_start + (s_end - s_start) * t


def _truncated_normal(rng: np.random.Generator, mean: float, std: float, lo: float, hi: float) -> float:
    """Sample a truncated normal by rejection (loop bound = 200, falls back to clamp)."""
    for _ in range(200):
        x = rng.normal(mean, std)
        if lo <= x <= hi:
            return float(x)
    return float(np.clip(rng.normal(mean, std), lo, hi))


def _extrapolate_one_year(series: pd.Series, rng: np.random.Generator, target_year: int) -> pd.Series:
    """Append one extrapolated point at ``target_year`` if missing.

    Growth rate drawn from Normal(mean_of_trailing_growth, std_of_trailing_growth).
    """
    if target_year in series.index:
        return series
    last = series.index.max()
    if target_year <= last:
        return series
    tail = series.iloc[-EXTRAPOLATION_WINDOW:]
    growth = tail.pct_change().dropna()
    if len(growth) == 0:
        return series
    g = rng.normal(growth.mean(), growth.std() if growth.std() > 0 else abs(growth.mean()) * 0.1 + 1e-4)
    new_value = series.iloc[-1] * (1.0 + g)
    extended = series.copy()
    extended.loc[target_year] = new_value
    return extended.sort_index()


# --- One simulation ---------------------------------------------------------
@dataclass
class SimulationDraw:
    cpi: pd.Series
    mad_per_usd: pd.Series
    eur_per_usd: pd.Series
    subindex_mults: dict[str, float]
    energy_passthrough: dict[str, float]


def _draw_one(rng: np.random.Generator, extrapolate_to: int = 2025) -> SimulationDraw:
    cpi = fetch.morocco_cpi()
    mad_usd = fetch.mad_per_usd()
    eur_usd = fetch.synthetic_eur_per_usd()

    # Perturb pre-1968 CPI lognormally per year.
    cpi_noisy = cpi.copy()
    for year in cpi.index:
        sigma = _sigma_curve(year, 1960, 1968, SIGMA_CPI_1960, SIGMA_CPI_1968)
        if sigma > 0:
            cpi_noisy.loc[year] = cpi.loc[year] * np.exp(rng.normal(0.0, sigma))

    # Perturb pre-1990 FX lognormally per year.
    mad_usd_noisy = mad_usd.copy()
    for year in mad_usd.index:
        sigma = _sigma_curve(year, 1960, 1990, SIGMA_FX_1960, SIGMA_FX_1990)
        if sigma > 0:
            mad_usd_noisy.loc[year] = mad_usd.loc[year] * np.exp(rng.normal(0.0, sigma))

    # Extrapolate to ``extrapolate_to`` (2025) if needed.
    cpi_noisy = _extrapolate_one_year(cpi_noisy, rng, extrapolate_to)
    mad_usd_noisy = _extrapolate_one_year(mad_usd_noisy, rng, extrapolate_to)
    eur_usd_ext = _extrapolate_one_year(eur_usd, rng, extrapolate_to)

    subindex_mults = {
        key: rng.normal(models.SUBINDEX_GROWTH_MULT[key], SUBINDEX_SIGMA[key])
        for key in ("food", "housing", "transport", "other")
    }
    energy_passthrough = {
        key: _truncated_normal(rng, *ENERGY_PASSTHROUGH_PRIOR[key])
        for key in ENERGY_PASSTHROUGH_PRIOR
    }
    return SimulationDraw(
        cpi=cpi_noisy,
        mad_per_usd=mad_usd_noisy,
        eur_per_usd=eur_usd_ext,
        subindex_mults=subindex_mults,
        energy_passthrough=energy_passthrough,
    )


def _compute_models_for_draw(draw: SimulationDraw, ref_year: int) -> dict[str, pd.Series]:
    """Recompute the four 'real_value' series for one Monte-Carlo draw."""
    # --- CPI ---
    cpi_real = (draw.cpi / draw.cpi.loc[ref_year]).rename("cpi")

    # --- Basket ---
    cpi_yoy = draw.cpi.pct_change().fillna(0.0)
    subs = {}
    for key in ("food", "housing", "transport", "other"):
        growth = cpi_yoy * draw.subindex_mults[key]
        level = (1.0 + growth).cumprod() * draw.cpi.iloc[0]
        level.iloc[0] = draw.cpi.iloc[0]
        subs[key] = level
    # Energy with subsidy regime
    energy_growth = pd.Series(index=draw.cpi.index, dtype=float)
    for year, g in cpi_yoy.items():
        if year < models.FUEL_SUBSIDY_REMOVAL_YEAR:
            mult = draw.energy_passthrough["pre_subsidy_removal"]
        elif year <= models.CATCH_UP_END_YEAR:
            mult = draw.energy_passthrough["catch_up"]
        else:
            mult = draw.energy_passthrough["post_subsidy_removal"]
        energy_growth.loc[year] = g * mult
    energy_level = (1.0 + energy_growth).cumprod() * draw.cpi.iloc[0]
    energy_level.iloc[0] = draw.cpi.iloc[0]
    subs["energy"] = energy_level
    weighted = sum(subs[k] * w for k, w in models.BASKET_WEIGHTS.items())
    basket_real = (weighted / weighted.loc[ref_year]).rename("basket")

    # --- FX ---
    common = draw.mad_per_usd.index.intersection(draw.eur_per_usd.index)
    mad_per_eur = draw.mad_per_usd.loc[common] / draw.eur_per_usd.loc[common]
    fx_real = (mad_per_eur / mad_per_eur.loc[ref_year]).rename("fx")

    # --- Combined ---
    aligned = pd.DataFrame({"cpi": cpi_real, "basket": basket_real, "fx": fx_real}).dropna()
    combined_real = np.exp(np.log(aligned).mean(axis=1)).rename("combined")

    return {"cpi": cpi_real, "basket": basket_real, "fx": fx_real, "combined": combined_real}


# --- Driver -----------------------------------------------------------------
@dataclass
class StochasticResult:
    bands: dict[str, pd.DataFrame]  # model_name -> DataFrame[p10, p50, p90]
    n_sims: int
    seed: int
    ref_year: int
    extrapolate_to: int


def simulate(n_sims: int = 2000, seed: int = 42, extrapolate_to: int = 2025) -> StochasticResult:
    """Run Monte Carlo simulation and return P10/P50/P90 bands for each model.

    Returns one DataFrame per model (cpi, basket, fx, combined) indexed by year
    with columns ``real_value_p10``, ``real_value_p50``, ``real_value_p90``.
    """
    rng = np.random.default_rng(seed)
    # Anchor ref_year on the deterministic CPI fetch (the latest year present)
    base_cpi = fetch.morocco_cpi()
    ref_year = min(extrapolate_to, base_cpi.index.max())

    # Pre-allocate per-model 2D arrays: simulations x years
    years = sorted(set(base_cpi.index) | {extrapolate_to})
    by_model: dict[str, list[pd.Series]] = {"cpi": [], "basket": [], "fx": [], "combined": []}

    for _ in range(n_sims):
        draw = _draw_one(rng, extrapolate_to=extrapolate_to)
        sim = _compute_models_for_draw(draw, ref_year)
        for k, s in sim.items():
            by_model[k].append(s)

    bands: dict[str, pd.DataFrame] = {}
    p_lo, p_md, p_hi = QUANTILES
    for k, series_list in by_model.items():
        # Outer-join all simulation series into a year x sim matrix
        wide = pd.concat(series_list, axis=1)
        wide.columns = range(len(series_list))
        df = pd.DataFrame(
            {
                "real_value_p10": wide.quantile(p_lo, axis=1),
                "real_value_p50": wide.quantile(p_md, axis=1),
                "real_value_p90": wide.quantile(p_hi, axis=1),
            }
        )
        df["deflator_p10"] = 1.0 / df["real_value_p90"]
        df["deflator_p50"] = 1.0 / df["real_value_p50"]
        df["deflator_p90"] = 1.0 / df["real_value_p10"]
        bands[k] = df

    return StochasticResult(
        bands=bands, n_sims=n_sims, seed=seed, ref_year=ref_year, extrapolate_to=extrapolate_to
    )
