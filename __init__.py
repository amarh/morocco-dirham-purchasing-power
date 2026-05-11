"""Moroccan dirham purchasing-power simulator, 1960-2025.

Sub-modules:
  fetch       Data acquisition from World Bank / FRED with disk caching.
  models      Deterministic models: CPI deflator, basket of goods, FX, combined.
  stochastic  Monte Carlo wrappers producing P10/P50/P90 uncertainty bands.
  plotting    Matplotlib PNGs and Plotly HTML output.
  report      Markdown report generation.
  main        Orchestrator: fetch -> model -> output.
"""

__version__ = "0.1.0"
