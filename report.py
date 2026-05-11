"""Markdown report combining numbers, narrative, and embedded charts.

The report is intentionally self-contained: a reader who only sees the .md
file plus the linked PNGs should understand what was modelled, what the
inputs were, and what the conclusions are.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from mad_purchasing_power.models import BASKET_WEIGHTS, ModelResult
from mad_purchasing_power.stochastic import StochasticResult

DECADE_ANCHORS = [1960, 1970, 1980, 1990, 2000, 2010, 2020]


def _decade_table(deterministic: dict[str, ModelResult], stochastic: StochasticResult, ref_year: int) -> str:
    rows = ["| Year | CPI | Basket | FX (vs EUR) | Combined | Combined P10-P90 |", "|---|---|---|---|---|---|"]
    for y in DECADE_ANCHORS + [ref_year, stochastic.extrapolate_to]:
        if y < 1960 or y not in deterministic["cpi"].data.index:
            continue
        cpi = deterministic["cpi"].data.loc[y, "real_value"]
        bsk = deterministic["basket"].data.loc[y, "real_value"]
        fxv = deterministic["fx"].data.loc[y, "real_value"] if y in deterministic["fx"].data.index else None
        cmb = deterministic["combined"].data.loc[y, "real_value"] if y in deterministic["combined"].data.index else None
        if y in stochastic.bands["combined"].index:
            band = stochastic.bands["combined"].loc[y]
            band_str = f"[{band.real_value_p10:.3f}, {band.real_value_p90:.3f}]"
        else:
            band_str = "—"
        fx_str = f"{fxv:.3f}" if fxv is not None else "—"
        cmb_str = f"{cmb:.3f}" if cmb is not None else "—"
        rows.append(f"| {y} | {cpi:.3f} | {bsk:.3f} | {fx_str} | {cmb_str} | {band_str} |")
    return "\n".join(rows)


def _deflator_examples(deterministic: dict[str, ModelResult], ref_year: int) -> str:
    rows = [f"| Year | CPI deflator | Basket deflator | Combined deflator |", "|---|---|---|---|"]
    for y in DECADE_ANCHORS:
        if y not in deterministic["cpi"].data.index:
            continue
        cpi = deterministic["cpi"].data.loc[y, "deflator_to_ref"]
        bsk = deterministic["basket"].data.loc[y, "deflator_to_ref"]
        cmb = deterministic["combined"].data.loc[y, "deflator_to_ref"]
        rows.append(f"| {y} | {cpi:.2f}× | {bsk:.2f}× | {cmb:.2f}× |")
    return "\n".join(rows)


def write_report(
    deterministic: dict[str, ModelResult],
    stochastic: StochasticResult,
    png_paths: dict[str, Path],
    html_path: Path,
    csv_paths: dict[str, Path],
    out_path: Path,
) -> Path:
    ref = next(iter(deterministic.values())).ref_year
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    one_mad_1960_today = deterministic["combined"].data.loc[1960, "deflator_to_ref"]
    one_mad_today_in_1960 = deterministic["combined"].data.loc[1960, "real_value"]
    pct_lost = (1 - one_mad_today_in_1960) * 100

    md = f"""# Moroccan dirham purchasing power, 1960-{stochastic.extrapolate_to}

*Generated {now} by `mad_purchasing_power`.*

## Headline finding

According to the **combined** model (geometric mean of CPI, basket, and FX-vs-EUR), a Moroccan dirham held in 1960 has retained roughly **{one_mad_today_in_1960*100:.1f}% of its purchasing power** by the reference year ({ref}). Equivalently, 1 MAD of 1960 buys what **{one_mad_1960_today:.1f} MAD of {ref}** buys today — the dirham has lost about **{pct_lost:.1f}%** of its real value over 64 years.

The four models tell complementary stories:

- **CPI deflator** (domestic prices): 1 MAD₁₉₆₀ = {deterministic["cpi"].data.loc[1960, "deflator_to_ref"]:.2f} MAD{ref}. Headline domestic inflation ≈ {(deterministic["cpi"].data.loc[1960, "deflator_to_ref"]) ** (1/(ref-1960)) - 1:.1%}/yr average.
- **Basket of essentials**: 1 MAD₁₉₆₀ = {deterministic["basket"].data.loc[1960, "deflator_to_ref"]:.2f} MAD{ref}. Slightly worse than headline CPI because food (weight {BASKET_WEIGHTS['food']:.0%}) historically inflates faster than the index average.
- **MAD vs synthetic EUR** (external): 1 MAD₁₉₆₀ = {deterministic["fx"].data.loc[1960, "deflator_to_ref"]:.2f} MAD{ref}. The most flattering measure — Eurozone currencies inflated alongside, so the dirham's *external* purchasing power held up better than its domestic one. Note this is **nominal** EUR comparison; it does not deflate by Eurozone inflation.
- **Combined**: geometric mean = {one_mad_1960_today:.2f} MAD{ref}.

## How to read the charts

All four models are rebased so that the reference year ({ref}) = 1.0. Past values < 1.0 mean a year-Y dirham bought less than a {ref} dirham buys today; values > 1.0 (only in the FX model around 2014-2018) mean it bought *more*.

The shaded bands are the 10th-to-90th percentile range across {stochastic.n_sims} Monte Carlo simulations. They widen where input data is uncertain (pre-1968 CPI, pre-1990 FX, the modelled basket sub-indices, and the 2025 extrapolation).

## Charts

### All four models on one axis

![All models comparison]({png_paths["comparison"].as_posix()})

### Per-model: deterministic line with P10-P90 uncertainty band

![CPI model]({png_paths["cpi"].as_posix()})

![Basket model]({png_paths["basket"].as_posix()})

![FX model]({png_paths["fx"].as_posix()})

![Combined model]({png_paths["combined"].as_posix()})

### Basket sub-indices (food, energy, housing, transport, other)

![Basket sub-indices]({png_paths["basket_subs"].as_posix()})

Notice the energy sub-index: subdued growth pre-2014 (subsidies absorbed ~45% of world-price moves), sharp jumps 2014-2016 (Caisse de Compensation phase-out), then tracks headline.

### Deflator view — how to convert old prices to today's dirhams

![Deflator]({png_paths["deflator"].as_posix()})

Log scale. Read it like: *a 100 MAD purchase in 1980 was worth roughly 100 × {deterministic["cpi"].data.loc[1980, "deflator_to_ref"]:.1f} = {100*deterministic["cpi"].data.loc[1980, "deflator_to_ref"]:.0f} MAD of {ref}* (CPI basis).

### Wage-hours perspective — labour cost of a fixed basket

![Wage hours]({png_paths["wage_hours"].as_posix()})

A complementary view: rather than asking *how much did 1 MAD buy?*, this asks *how many hours of minimum-wage work did it take to buy a fixed real basket?*

- **{int(deterministic["wage_hours"].data.index.min())}**: {deterministic["wage_hours"].data.iloc[0]["wage_hours"]:.1f} hours of SMIG work for 100 MAD of {ref}-equivalent stuff.
- **{ref}**: {deterministic["wage_hours"].data.loc[ref, "wage_hours"]:.2f} hours.

Real minimum-wage purchasing power per hour is **{deterministic["wage_hours"].data.iloc[0]["wage_hours"] / deterministic["wage_hours"].data.loc[ref, "wage_hours"]:.2f}× higher** in {ref} than in {int(deterministic["wage_hours"].data.index.min())}. This is the labour-productivity / real-wage growth story — and notice the early-1980s setback in the bottom panel: real wages dipped under post-oil-shock austerity before recovering after 1985.

### Urban vs rural CPI

![Urban vs rural]({png_paths["urban_rural"].as_posix()})

The urban and rural lines here are **modelled** (urban inflation set to 1.02× headline growth, rural to 0.97× headline) unless override CSVs are present. Real HCP IPC urbain and IPC rural would give sharper detail — drop `overrides/urban_cpi.csv` and `overrides/rural_cpi.csv` to enable.

### Interactive

For zoomable, hoverable versions of all four panels, open [`{html_path.name}`]({html_path.as_posix()}) in a browser.

## Decade-by-decade real value of 1 MAD

Each cell is the real value of 1 MAD of that year expressed as a fraction of {ref}'s dirham:

{_decade_table(deterministic, stochastic, ref)}

## Deflator: equivalent MAD of {ref} per 1 MAD of year Y

{_deflator_examples(deterministic, ref)}

## Methodology

### Data sources

All series fetched from the **World Bank Open Data API**:

| Series | Indicator | Use |
|---|---|---|
| Morocco CPI | `MAR/FP.CPI.TOTL` (2010=100) | Domestic price level |
| Morocco GDP deflator | `MAR/NY.GDP.DEFL.ZS` | Cross-check pre-1968 |
| MAD per USD | `MAR/PA.NUS.FCRF` | FX leg 1 |
| FRF per USD | `FRA/PA.NUS.FCRF` | Synthetic EUR 1960-1998 |
| DEM per USD | `DEU/PA.NUS.FCRF` | Synthetic EUR 1960-1998 |
| EUR per USD | `EMU/PA.NUS.FCRF` | EUR 1999- |

Synthetic EUR = average of (FRF/USD ÷ 6.55957) and (DEM/USD ÷ 1.95583), the official irrevocable conversion rates fixed on 1998-12-31 (EU Regulation 2866/98).

### Models

1. **CPI deflator** — pure headline CPI, rebased to {ref}.
2. **Basket of essentials** — five sub-indices (food, energy, housing, transport, other) weighted by approximate HCP IPC weights. Sub-index growth is modelled as a multiplier of headline CPI growth (food 1.15×, housing 1.10×, transport 1.00×, other 1.00×). Energy uses an explicit subsidy regime: 0.55× pass-through pre-2014, 2.50× catch-up 2014-2016, 1.00× from 2017. **These multipliers are calibrated, not measured** — swap for direct HCP sub-index data when available.
3. **MAD vs synthetic EUR** — MAD/EUR = MAD/USD ÷ EUR/USD, with synthetic EUR pre-1999.
4. **Combined** — geometric mean of the three real-value series. The reference-year value is preserved at exactly 1.0.

### Stochastic layer

Monte Carlo with {stochastic.n_sims} simulations, seed {stochastic.seed}. Uncertainty sources:

- Pre-1968 CPI: ``LogNormal(0, σ_y)`` multiplier with σ decaying linearly from 0.15 in 1960 to 0 by 1968.
- Pre-1990 MAD/USD: same idea, σ from 0.05 to 0.
- Basket sub-index multipliers and energy pass-through: drawn from truncated normals around the central values each simulation.
- 2025 extrapolation: trailing-5-year growth rate Normal-distributed.

The band on each chart is the 10th-to-90th percentile across simulations.

## Caveats

1. **2025 is extrapolated**, not measured. World Bank's Morocco CPI series currently ends in 2024. The 2025 point is a one-step ahead forecast with documented uncertainty bands.
2. The **basket sub-indices are modelled** from headline CPI plus subsidy-regime rules, not from HCP's published sub-indices. The basket model's strength is showing *how* category divergence would shift the headline number; for exact category prices you'd need to plug in HCP data directly.
3. **The FX model is nominal**, not deflated by Eurozone inflation. It compares MAD's *nominal* EUR-equivalent value over time. A "real EUR purchasing power" version would multiply by Eurozone HICP/MAD-CPI ratio; that's a worthwhile v0.2 enhancement.
4. **Parallel-market FX** before the 1985-1993 trade liberalisation could differ from World Bank's official-rate series by 5-15%. The pre-1990 stochastic noise band captures part of this.
5. **Urban / rural CPI is approximated** with constant growth multipliers (1.02× and 0.97× headline). The true HCP IPC urbain / IPC rural sub-series would tell a richer story — they diverge most during commodity-price spikes (1973, 2008, 2022). Drop CSVs into `overrides/` to use real data.
6. **The SMIG schedule** is compiled by hand from Ministry of Labour decrees and may be off by ±1 year on the timing of revisions or ±5% on intermediate values. Pre-1962 SMIG is back-extrapolated by CPI from the 1962 decree — a polite fiction (no SMIG existed) but defensible for "what real wages would have been at SMIG-equivalent labour."

## Overrides for HCP / other authoritative data

Drop CSV files into the `overrides/` directory to replace any modelled series with real data. Supported names:

- `food_subindex.csv`, `energy_subindex.csv`, `housing_subindex.csv`, `transport_subindex.csv`, `other_subindex.csv` — basket sub-indices
- `urban_cpi.csv`, `rural_cpi.csv` — urban / rural CPI variants

CSV format: first column = year, second column = index level. Absolute base doesn't matter (models rebase to the reference year). See `overrides/README.md`.

## Data files

Raw and modelled series exported as CSV:

"""
    for k, p in csv_paths.items():
        md += f"- [`{p.name}`]({p.as_posix()}) — {k}\n"

    out_path.write_text(md, encoding="utf-8")
    return out_path
