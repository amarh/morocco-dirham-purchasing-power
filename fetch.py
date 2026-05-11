"""Data acquisition for the MAD purchasing-power simulator.

All series are fetched from the World Bank Open Data API (free, no key required),
cached as JSON files in ``data_cache/`` so subsequent runs are offline.

Indicators used:
  FP.CPI.TOTL        Consumer Price Index, 2010 = 100
  NY.GDP.DEFL.ZS     GDP deflator, 2015 = 100 (fallback for pre-1968 CPI)
  PA.NUS.FCRF        Official exchange rate, local-currency-units per USD (period avg)

Countries:
  MAR  Morocco        for CPI, GDP deflator, MAD/USD
  FRA  France         for FRF/USD (pre-1999 synthetic EUR)
  DEU  Germany        for DEM/USD (pre-1999 synthetic EUR)
  EMU  Euro area      for EUR/USD (1999-)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pandas as pd
import requests

PACKAGE_DIR: Final[Path] = Path(__file__).resolve().parent
CACHE_DIR: Final[Path] = PACKAGE_DIR / "data_cache"
WB_BASE: Final[str] = "https://api.worldbank.org/v2"

# Official irrevocable conversion rates fixed on 1998-12-31 by EU regulation 2866/98.
FRF_PER_EUR: Final[float] = 6.55957
DEM_PER_EUR: Final[float] = 1.95583


def _cache_path(country: str, indicator: str, start: int, end: int) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"wb_{country}_{indicator}_{start}_{end}.json"


def _fetch_wb_indicator(
    country: str, indicator: str, start: int = 1960, end: int = 2025
) -> pd.Series:
    """Fetch a World Bank indicator as a year-indexed Series of floats.

    Caches the raw JSON response so reruns are offline.
    """
    cache = _cache_path(country, indicator, start, end)
    if cache.exists():
        raw = json.loads(cache.read_text(encoding="utf-8"))
    else:
        url = f"{WB_BASE}/country/{country}/indicator/{indicator}"
        params = {"format": "json", "date": f"{start}:{end}", "per_page": 500}
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                resp = requests.get(url, params=params, timeout=60)
                resp.raise_for_status()
                raw = resp.json()
                cache.write_text(json.dumps(raw), encoding="utf-8")
                last_exc = None
                break
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_exc = exc
        if last_exc is not None:
            raise RuntimeError(
                f"World Bank API request failed after 3 attempts for {country}/{indicator}: {last_exc}"
            ) from last_exc

    if not isinstance(raw, list) or len(raw) < 2 or raw[1] is None:
        raise RuntimeError(f"World Bank returned no data for {country}/{indicator}")

    observations = raw[1]
    pairs = [(int(o["date"]), o["value"]) for o in observations if o.get("value") is not None]
    if not pairs:
        raise RuntimeError(f"World Bank series empty for {country}/{indicator}")

    series = pd.Series(dict(pairs), name=f"{country}_{indicator}").sort_index()
    series.index.name = "year"
    return series.astype(float)


def morocco_cpi(start: int = 1960, end: int = 2025) -> pd.Series:
    """Morocco CPI, 2010 = 100. World Bank coverage starts ~1968."""
    return _fetch_wb_indicator("MAR", "FP.CPI.TOTL", start, end)


def morocco_gdp_deflator(start: int = 1960, end: int = 2025) -> pd.Series:
    """Morocco GDP deflator, used to extend CPI back to 1960 where CPI is missing."""
    return _fetch_wb_indicator("MAR", "NY.GDP.DEFL.ZS", start, end)


def mad_per_usd(start: int = 1960, end: int = 2025) -> pd.Series:
    """Moroccan dirhams per US dollar, annual period average."""
    return _fetch_wb_indicator("MAR", "PA.NUS.FCRF", start, end)


def frf_per_usd(start: int = 1960, end: int = 1998) -> pd.Series:
    """French francs per US dollar, used for pre-1999 synthetic EUR."""
    return _fetch_wb_indicator("FRA", "PA.NUS.FCRF", start, end)


def dem_per_usd(start: int = 1960, end: int = 1998) -> pd.Series:
    """Deutsche marks per US dollar, used for pre-1999 synthetic EUR."""
    return _fetch_wb_indicator("DEU", "PA.NUS.FCRF", start, end)


def eur_per_usd(start: int = 1999, end: int = 2025) -> pd.Series:
    """Euros per US dollar, post-introduction."""
    return _fetch_wb_indicator("EMU", "PA.NUS.FCRF", start, end)


def synthetic_eur_per_usd(start: int = 1960, end: int = 2025) -> pd.Series:
    """EUR/USD reconstructed back to 1960.

    Pre-1999: average of (FRF/USD / 6.55957) and (DEM/USD / 1.95583), each weighted 0.5.
    Post-1999: official ECB EUR/USD from World Bank.

    The average of FRF- and DEM-implied EUR captures the two largest legacy basket
    components and smooths country-specific monetary shocks (e.g. 1992-93 ERM crisis).
    """
    pre = pd.DataFrame(
        {
            "via_frf": frf_per_usd(start, min(end, 1998)) / FRF_PER_EUR,
            "via_dem": dem_per_usd(start, min(end, 1998)) / DEM_PER_EUR,
        }
    ).mean(axis=1)
    pre.name = "synthetic_eur_per_usd"

    if end < 1999:
        return pre

    post = eur_per_usd(max(start, 1999), end)
    return pd.concat([pre, post]).sort_index()
