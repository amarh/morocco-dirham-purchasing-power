# Moroccan dirham purchasing-power simulator, 1960–2025

Models the real value of the Moroccan dirham over its entire history (since the
1960 introduction replacing the Moroccan franc) under four complementary lenses:

| Model | What it measures |
|---|---|
| **CPI deflator** | Domestic purchasing power via headline CPI |
| **Basket of essentials** | Weighted food / energy / housing / transport / other, with explicit 2014 fuel-subsidy structural break |
| **MAD vs synthetic EUR** | External purchasing power; pre-1999 EUR is reconstructed from the French franc and Deutsche mark via the official EU irrevocable conversion rates |
| **Combined** | Geometric mean of the three above |

Plus two side analyses:

- **Wage-hours** — how many SMIG (minimum-wage) hours it took to buy a fixed real basket over time. Captures real-wage / labour-productivity growth.
- **Urban vs rural CPI** — variants modelled as multipliers of headline CPI (overrideable via CSV when authoritative HCP data is available).

Every series is run through Monte Carlo with calibrated uncertainty priors
(pre-1968 CPI quality, pre-1990 parallel-market FX, basket sub-index
multipliers, energy subsidy pass-through, 2025 extrapolation), yielding
P10/P50/P90 uncertainty bands.

## Headline finding

Per the combined model, **a 1960 dirham has retained ≈ 11.7 % of its purchasing power** by 2024.
Equivalently, 1 MAD of 1960 buys what about 8.5 MAD of 2024 buys today — the dirham has lost ~88 % of its real value over 64 years.

The four lenses tell different stories:

| Lens | 1 MAD₁₉₆₀ = ? MAD₂₀₂₄ |
|---|---|
| Headline CPI | 13.0× |
| Basket of essentials | 15.4× |
| MAD vs synthetic EUR | 3.1× |
| Combined | 8.5× |

The FX lens is the most flattering because the euro inflated alongside the
dirham; the basket is the harshest because food (38 % weight) inflates faster
than headline.

A complementary labour-cost view: in 1960 it took **13.1 hours** of SMIG work
to buy what 100 MAD buys today; in 2024 it takes **5.85 hours**. Real
minimum-wage purchasing power per hour is roughly **2.2× higher** today.

## Quick start

```bash
pip install -r requirements.txt
python -m mad_purchasing_power              # 2000 Monte-Carlo simulations (default)
python -m mad_purchasing_power --sims 5000  # tighter bands, slower
python -m mad_purchasing_power --end-year 2026 --seed 7
```

Outputs land in `output/`:

- `output/report.md` — markdown report with embedded charts and methodology
- `output/html/dashboard.html` — zoomable Plotly dashboard
- `output/png/*.png` — 9 static charts
- `output/csv/*.csv` — 11 underlying time series

Data is fetched once from the World Bank Open Data API (free, no key needed)
and cached in `data_cache/` — subsequent runs are offline.

## Architecture

```
mad_purchasing_power/
├── fetch.py        World Bank API client with disk caching
├── models.py       Deterministic models: CPI, basket, FX, combined, urban/rural, wage-hours
├── wages.py        SMIG-industrie historical schedule (20 decrees, 1962–2024)
├── stochastic.py   Monte Carlo wrapper with calibrated uncertainty priors
├── plotting.py     Matplotlib PNGs + Plotly HTML dashboard
├── report.py       Markdown report assembler
├── overrides.py    CSV override loader for HCP sub-indices
├── main.py         Orchestrator + CLI
├── overrides/      Drop HCP CSVs here (see overrides/README.md)
├── data_cache/     Cached API responses (gitignored)
└── output/         Generated artifacts (report, PNGs, HTML, CSVs)
```

## Data sources

All series fetched from the **World Bank Open Data API**:

| Series | Indicator | Use |
|---|---|---|
| Morocco CPI | `MAR/FP.CPI.TOTL` (2010 = 100) | Domestic price level |
| Morocco GDP deflator | `MAR/NY.GDP.DEFL.ZS` | Pre-1968 cross-check |
| MAD per USD | `MAR/PA.NUS.FCRF` | FX leg 1 |
| FRF per USD | `FRA/PA.NUS.FCRF` | Synthetic EUR 1960–1998 |
| DEM per USD | `DEU/PA.NUS.FCRF` | Synthetic EUR 1960–1998 |
| EUR per USD | `EMU/PA.NUS.FCRF` | EUR 1999– |

The synthetic pre-1999 EUR is the simple average of `FRF/USD ÷ 6.55957` and
`DEM/USD ÷ 1.95583` — the irrevocable conversion rates fixed on 1998-12-31 by
EU Regulation 2866/98.

The SMIG schedule is hand-compiled from Ministry of Labour decrees, HCP labour
bulletins, and ILO STATISTICS / NORMLEX Morocco profile (see [wages.py](wages.py)).

## Plugging in authoritative HCP data

The basket and urban/rural CPI models are *modelled* approximations — the
World Bank doesn't expose Morocco CPI sub-indices, and HCP doesn't publish via
a public API. If you have authoritative HCP IPC sub-series, drop CSVs into
`overrides/`:

- `food_subindex.csv`, `energy_subindex.csv`, `housing_subindex.csv`,
  `transport_subindex.csv`, `other_subindex.csv`
- `urban_cpi.csv`, `rural_cpi.csv`

CSV format: `year,value` (header optional). Absolute base doesn't matter —
models rebase to the reference year. See [overrides/README.md](overrides/README.md).

## Caveats

1. **2025 is extrapolated** by a one-step trailing-5-year-growth forecast with
   uncertainty bands. World Bank's Morocco CPI series currently ends in 2024.
2. **Basket sub-indices are modelled** from headline CPI plus subsidy-regime
   rules, not measured. Override mechanism above is the upgrade path.
3. **FX model is nominal**, not Eurozone-CPI-deflated. It compares the dirham's
   *nominal* EUR-equivalent value over time, not its real European purchasing
   power.
4. **Parallel-market FX** before the 1985–1993 trade liberalisation could
   diverge from World Bank's official rate by 5–15 %. The pre-1990 stochastic
   noise band captures part of this.
5. **The SMIG schedule** may be off by ±1 year on the timing of revisions.
   Pre-1962 SMIG is back-extrapolated by CPI (no SMIG existed before 1962).

## Methodology in one paragraph

CPI deflator and the basket model both rebase index levels to the reference
year (latest year in the WB series, currently 2024) and report the inverse as
"real value of 1 MAD." The FX model converts MAD-per-USD into MAD-per-EUR via
a synthesised pre-1999 EUR. The combined index is the **geometric** mean of
the three real-value series — the natural aggregator for ratio data, which
preserves the reference-year value at exactly 1.0. Monte Carlo perturbs the
known-noisy inputs (pre-1968 CPI, pre-1990 parallel-market FX, basket
sub-index multipliers, energy subsidy pass-through coefficients, 2025
extrapolation) and reports P10/P50/P90 bands across simulations.

See `output/report.md` for a full write-up with charts and decade tables, and
[models.py](models.py), [stochastic.py](stochastic.py) for implementation.

## License

Choose whatever you want for your own fork. The World Bank data is freely
available; the SMIG schedule and methodology in this repo are public domain.
