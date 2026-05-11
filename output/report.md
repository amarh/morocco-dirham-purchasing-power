# Moroccan dirham purchasing power, 1960-2025

*Generated 2026-05-11 13:30 by `mad_purchasing_power`.*

## Headline finding

According to the **combined** model (geometric mean of CPI, basket, and FX-vs-EUR), a Moroccan dirham held in 1960 has retained roughly **11.7% of its purchasing power** by the reference year (2024). Equivalently, 1 MAD of 1960 buys what **8.5 MAD of 2024** buys today — the dirham has lost about **88.3%** of its real value over 64 years.

The four models tell complementary stories:

- **CPI deflator** (domestic prices): 1 MAD₁₉₆₀ = 13.03 MAD2024. Headline domestic inflation ≈ 4.1%/yr average.
- **Basket of essentials**: 1 MAD₁₉₆₀ = 15.44 MAD2024. Slightly worse than headline CPI because food (weight 38%) historically inflates faster than the index average.
- **MAD vs synthetic EUR** (external): 1 MAD₁₉₆₀ = 3.08 MAD2024. The most flattering measure — Eurozone currencies inflated alongside, so the dirham's *external* purchasing power held up better than its domestic one. Note this is **nominal** EUR comparison; it does not deflate by Eurozone inflation.
- **Combined**: geometric mean = 8.53 MAD2024.

## How to read the charts

All four models are rebased so that the reference year (2024) = 1.0. Past values < 1.0 mean a year-Y dirham bought less than a 2024 dirham buys today; values > 1.0 (only in the FX model around 2014-2018) mean it bought *more*.

The shaded bands are the 10th-to-90th percentile range across 500 Monte Carlo simulations. They widen where input data is uncertain (pre-1968 CPI, pre-1990 FX, the modelled basket sub-indices, and the 2025 extrapolation).

## Charts

### All four models on one axis

![All models comparison](png/comparison.png)

### Per-model: deterministic line with P10-P90 uncertainty band

![CPI model](png/cpi.png)

![Basket model](png/basket.png)

![FX model](png/fx.png)

![Combined model](png/combined.png)

### Basket sub-indices (food, energy, housing, transport, other)

![Basket sub-indices](png/basket_subindices.png)

Notice the energy sub-index: subdued growth pre-2014 (subsidies absorbed ~45% of world-price moves), sharp jumps 2014-2016 (Caisse de Compensation phase-out), then tracks headline.

### Deflator view — how to convert old prices to today's dirhams

![Deflator](png/deflator.png)

Log scale. Read it like: *a 100 MAD purchase in 1980 was worth roughly 100 × 4.6 = 459 MAD of 2024* (CPI basis).

### Wage-hours perspective — labour cost of a fixed basket

![Wage hours](png/wage_hours.png)

A complementary view: rather than asking *how much did 1 MAD buy?*, this asks *how many hours of minimum-wage work did it take to buy a fixed real basket?*

- **1960**: 13.1 hours of SMIG work for 100 MAD of 2024-equivalent stuff.
- **2024**: 5.85 hours.

Real minimum-wage purchasing power per hour is **2.24× higher** in 2024 than in 1960. This is the labour-productivity / real-wage growth story — and notice the early-1980s setback in the bottom panel: real wages dipped under post-oil-shock austerity before recovering after 1985.

### Urban vs rural CPI

![Urban vs rural](png/urban_rural.png)

The urban and rural lines here are **modelled** (urban inflation set to 1.02× headline growth, rural to 0.97× headline) unless override CSVs are present. Real HCP IPC urbain and IPC rural would give sharper detail — drop `overrides/urban_cpi.csv` and `overrides/rural_cpi.csv` to enable.

### Interactive

For zoomable, hoverable versions of all four panels, open [`dashboard.html`](html/dashboard.html) in a browser.

## Decade-by-decade real value of 1 MAD

Each cell is the real value of 1 MAD of that year expressed as a fraction of 2024's dirham:

| Year | CPI | Basket | FX (vs EUR) | Combined | Combined P10-P90 |
|---|---|---|---|---|---|
| 1960 | 0.077 | 0.065 | 0.324 | 0.117 | [0.101, 0.135] |
| 1970 | 0.096 | 0.082 | 0.346 | 0.140 | [0.133, 0.145] |
| 1980 | 0.218 | 0.194 | 0.465 | 0.270 | [0.262, 0.276] |
| 1990 | 0.439 | 0.410 | 0.925 | 0.550 | [0.542, 0.557] |
| 2000 | 0.645 | 0.621 | 0.912 | 0.715 | [0.709, 0.720] |
| 2010 | 0.772 | 0.753 | 1.037 | 0.844 | [0.840, 0.848] |
| 2020 | 0.863 | 0.851 | 1.008 | 0.905 | [0.902, 0.907] |
| 2024 | 1.000 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] |

## Deflator: equivalent MAD of 2024 per 1 MAD of year Y

| Year | CPI deflator | Basket deflator | Combined deflator |
|---|---|---|---|
| 1960 | 13.03× | 15.44× | 8.53× |
| 1970 | 10.41× | 12.21× | 7.16× |
| 1980 | 4.59× | 5.15× | 3.71× |
| 1990 | 2.28× | 2.44× | 1.82× |
| 2000 | 1.55× | 1.61× | 1.40× |
| 2010 | 1.30× | 1.33× | 1.18× |
| 2020 | 1.16× | 1.17× | 1.11× |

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

1. **CPI deflator** — pure headline CPI, rebased to 2024.
2. **Basket of essentials** — five sub-indices (food, energy, housing, transport, other) weighted by approximate HCP IPC weights. Sub-index growth is modelled as a multiplier of headline CPI growth (food 1.15×, housing 1.10×, transport 1.00×, other 1.00×). Energy uses an explicit subsidy regime: 0.55× pass-through pre-2014, 2.50× catch-up 2014-2016, 1.00× from 2017. **These multipliers are calibrated, not measured** — swap for direct HCP sub-index data when available.
3. **MAD vs synthetic EUR** — MAD/EUR = MAD/USD ÷ EUR/USD, with synthetic EUR pre-1999.
4. **Combined** — geometric mean of the three real-value series. The reference-year value is preserved at exactly 1.0.

### Stochastic layer

Monte Carlo with 500 simulations, seed 42. Uncertainty sources:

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

- [`deterministic_cpi.csv`](csv/deterministic_cpi.csv) — deterministic_cpi
- [`deterministic_basket.csv`](csv/deterministic_basket.csv) — deterministic_basket
- [`deterministic_fx.csv`](csv/deterministic_fx.csv) — deterministic_fx
- [`deterministic_combined.csv`](csv/deterministic_combined.csv) — deterministic_combined
- [`deterministic_urban_cpi.csv`](csv/deterministic_urban_cpi.csv) — deterministic_urban_cpi
- [`deterministic_rural_cpi.csv`](csv/deterministic_rural_cpi.csv) — deterministic_rural_cpi
- [`deterministic_wage_hours.csv`](csv/deterministic_wage_hours.csv) — deterministic_wage_hours
- [`stochastic_cpi.csv`](csv/stochastic_cpi.csv) — stochastic_cpi
- [`stochastic_basket.csv`](csv/stochastic_basket.csv) — stochastic_basket
- [`stochastic_fx.csv`](csv/stochastic_fx.csv) — stochastic_fx
- [`stochastic_combined.csv`](csv/stochastic_combined.csv) — stochastic_combined
