"""Plotting layer: matplotlib PNGs and a single interactive Plotly HTML dashboard.

Structural break annotations are drawn on every chart so the major regime
changes are visible:

  1973  First oil shock (energy import bill triples)
  1979  Second oil shock
  1981  Casablanca bread riots (subsidy reduction protests)
  1983  IMF Structural Adjustment Program signed
  1990  Trade liberalisation, FX market reforms begin
  2008  Global financial crisis (food/fuel price spike then collapse)
  2014  Fuel subsidy removal (Caisse de Compensation phase-out)
  2018  MAD fluctuation band widened from ±0.3% to ±2.5%
  2020  COVID-19 shock
  2022  Russia-Ukraine war: grain & energy prices spike
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from mad_purchasing_power.models import ModelResult
from mad_purchasing_power.stochastic import StochasticResult

STRUCTURAL_BREAKS: Final[list[tuple[int, str]]] = [
    (1973, "1st oil shock"),
    (1979, "2nd oil shock"),
    (1983, "IMF SAP"),
    (1990, "FX reform"),
    (2008, "GFC"),
    (2014, "Fuel subsidy lifted"),
    (2018, "FX band widened"),
    (2020, "COVID"),
    (2022, "Russia-Ukraine"),
]

MODEL_COLORS: Final[dict[str, str]] = {
    "cpi": "#1f77b4",
    "basket": "#d62728",
    "fx": "#2ca02c",
    "combined": "#9467bd",
}
MODEL_LABELS: Final[dict[str, str]] = {
    "cpi": "CPI deflator",
    "basket": "Basket of essentials",
    "fx": "MAD vs synthetic EUR",
    "combined": "Combined index",
}


# --- Matplotlib --------------------------------------------------------------
def _annotate_breaks_mpl(ax: plt.Axes, ymin: float, ymax: float) -> None:
    for year, label in STRUCTURAL_BREAKS:
        ax.axvline(year, color="grey", linewidth=0.5, linestyle="--", alpha=0.4)
        ax.text(
            year,
            ymax,
            label,
            rotation=90,
            fontsize=7,
            color="grey",
            va="top",
            ha="right",
            alpha=0.7,
        )


def plot_model_band(
    name: str,
    deterministic: ModelResult,
    band: pd.DataFrame,
    out_path: Path,
) -> Path:
    """One model: deterministic line + P10/P90 shaded band."""
    fig, ax = plt.subplots(figsize=(11, 6))
    color = MODEL_COLORS[name]
    det = deterministic.data["real_value"]
    ax.fill_between(
        band.index,
        band["real_value_p10"],
        band["real_value_p90"],
        color=color,
        alpha=0.2,
        label="P10-P90 band",
    )
    ax.plot(band.index, band["real_value_p50"], color=color, linewidth=1.0, alpha=0.6, label="P50 (Monte Carlo)")
    ax.plot(det.index, det.values, color=color, linewidth=2.0, label="Deterministic")
    ax.axhline(1.0, color="black", linewidth=0.5, alpha=0.3)
    ax.set_xlim(1960, max(band.index.max(), det.index.max()))
    ax.set_ylim(0, max(1.2, band["real_value_p90"].max() * 1.05))
    ax.set_xlabel("Year")
    ax.set_ylabel(f"Real value of 1 MAD (rebased to {deterministic.ref_year} = 1)")
    ax.set_title(f"Moroccan dirham purchasing power — {MODEL_LABELS[name]}")
    _annotate_breaks_mpl(ax, *ax.get_ylim())
    ax.legend(loc="upper left", framealpha=0.9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_comparison(
    deterministic_models: dict[str, ModelResult],
    stochastic: StochasticResult,
    out_path: Path,
) -> Path:
    """All four models overlaid for comparison."""
    fig, ax = plt.subplots(figsize=(12, 7))
    for name, det in deterministic_models.items():
        color = MODEL_COLORS[name]
        band = stochastic.bands[name]
        ax.fill_between(
            band.index,
            band["real_value_p10"],
            band["real_value_p90"],
            color=color,
            alpha=0.15,
        )
        ax.plot(det.data.index, det.data["real_value"], color=color, linewidth=1.8, label=MODEL_LABELS[name])
    ax.axhline(1.0, color="black", linewidth=0.5, alpha=0.3)
    ax.set_xlim(1960, 2025)
    ax.set_ylim(0, 1.3)
    ax.set_xlabel("Year")
    ax.set_ylabel(f"Real value of 1 MAD (rebased to {next(iter(deterministic_models.values())).ref_year} = 1)")
    ax.set_title("Moroccan dirham purchasing power — all four models, 1960-2025")
    _annotate_breaks_mpl(ax, 0, 1.3)
    ax.legend(loc="upper left", framealpha=0.9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_deflator(
    deterministic_models: dict[str, ModelResult],
    out_path: Path,
) -> Path:
    """Inverse view: how many 2024 MAD = 1 MAD of year Y. Log scale."""
    fig, ax = plt.subplots(figsize=(12, 7))
    for name, det in deterministic_models.items():
        ax.plot(
            det.data.index,
            det.data["deflator_to_ref"],
            color=MODEL_COLORS[name],
            linewidth=1.8,
            label=MODEL_LABELS[name],
        )
    ax.set_yscale("log")
    ax.set_xlim(1960, 2025)
    ref = next(iter(deterministic_models.values())).ref_year
    ax.set_xlabel("Year")
    ax.set_ylabel(f"MAD of {ref} equivalent to 1 MAD of year Y (log scale)")
    ax.set_title(f"Cumulative deflator — how to convert old prices to {ref} dirhams")
    _annotate_breaks_mpl(ax, *ax.get_ylim())
    ax.legend(loc="upper right", framealpha=0.9)
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_wage_hours(wage_model: ModelResult, out_path: Path) -> Path:
    """Two panels: SMIG schedule (top) and wage-hours-per-fixed-basket (bottom)."""
    fig, (ax_top, ax_bot) = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
    d = wage_model.data
    ref = wage_model.ref_year

    # Top: SMIG hourly rate, log scale
    ax_top.plot(d.index, d["smig_mad_per_hour"], color="#8B4513", linewidth=1.8)
    ax_top.set_yscale("log")
    ax_top.set_ylabel("SMIG (MAD per hour, log scale)")
    ax_top.set_title("Moroccan minimum wage (SMIG-industrie) and real wage-hours, 1960-2025")
    ax_top.grid(True, which="both", alpha=0.3)
    _annotate_breaks_mpl(ax_top, *ax_top.get_ylim())

    # Bottom: hours of SMIG to buy a fixed-real basket
    ax_bot.plot(d.index, d["wage_hours"], color="#8B4513", linewidth=1.8, label="Hours to buy 100 MAD of " + str(ref) + "-stuff")
    ax_bot.axhline(d.loc[ref, "wage_hours"], color="black", linewidth=0.5, alpha=0.3, linestyle=":")
    ax_bot.set_xlabel("Year")
    ax_bot.set_ylabel(f"SMIG-hours to buy 100 MAD of {ref}-equivalent stuff")
    ax_bot.set_xlim(1960, 2025)
    ax_bot.grid(True, alpha=0.3)
    ax_bot.legend(loc="upper right", framealpha=0.9)
    _annotate_breaks_mpl(ax_bot, *ax_bot.get_ylim())

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_urban_rural(
    urban: ModelResult,
    rural: ModelResult,
    headline: ModelResult,
    out_path: Path,
) -> Path:
    """Compare urban CPI, rural CPI, and headline CPI on one chart."""
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.plot(headline.data.index, headline.data["real_value"], color="#1f77b4", linewidth=2.0, label="Headline CPI", linestyle="-")
    ax.plot(urban.data.index, urban.data["real_value"], color="#ff7f0e", linewidth=1.5, label="Urban CPI", linestyle="--")
    ax.plot(rural.data.index, rural.data["real_value"], color="#2ca02c", linewidth=1.5, label="Rural CPI", linestyle="--")
    ax.axhline(1.0, color="black", linewidth=0.5, alpha=0.3)
    ax.set_xlim(1960, 2025)
    ax.set_ylim(0, 1.2)
    ref = headline.ref_year
    ax.set_xlabel("Year")
    ax.set_ylabel(f"Real value of 1 MAD (rebased to {ref} = 1)")
    ax.set_title("Urban vs rural CPI variants — modelled unless override CSVs are provided")
    _annotate_breaks_mpl(ax, 0, 1.2)
    ax.legend(loc="upper left", framealpha=0.9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_basket_subindices(basket: ModelResult, out_path: Path) -> Path:
    """Show the five sub-indices that make up the basket."""
    fig, ax = plt.subplots(figsize=(12, 7))
    df = basket.data
    sub_cols = [c for c in df.columns if c.endswith("_level")]
    ref = basket.ref_year
    for col in sub_cols:
        rebased = df[col] / df.loc[ref, col]
        ax.plot(df.index, rebased, linewidth=1.5, label=col.replace("_level", ""))
    ax.axhline(1.0, color="black", linewidth=0.5, alpha=0.3)
    ax.set_xlim(1960, 2025)
    ax.set_xlabel("Year")
    ax.set_ylabel(f"Sub-index level (rebased to {ref} = 1)")
    ax.set_title("Basket sub-indices — food, energy, housing, transport, other")
    _annotate_breaks_mpl(ax, *ax.get_ylim())
    ax.legend(loc="upper left", framealpha=0.9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


# --- Plotly dashboard --------------------------------------------------------
def _add_breaks_plotly(fig: go.Figure, row: int, col: int) -> None:
    for year, label in STRUCTURAL_BREAKS:
        fig.add_vline(
            x=year,
            line_width=0.5,
            line_dash="dash",
            line_color="grey",
            opacity=0.4,
            row=row,
            col=col,
        )


def plotly_dashboard(
    deterministic_models: dict[str, ModelResult],
    stochastic: StochasticResult,
    out_path: Path,
) -> Path:
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[MODEL_LABELS[k] for k in ("cpi", "basket", "fx", "combined")],
        shared_xaxes=True,
        horizontal_spacing=0.08,
        vertical_spacing=0.12,
    )
    positions = {"cpi": (1, 1), "basket": (1, 2), "fx": (2, 1), "combined": (2, 2)}
    for name, (r, c) in positions.items():
        det = deterministic_models[name].data["real_value"]
        band = stochastic.bands[name]
        color = MODEL_COLORS[name]

        # Band as two filled traces
        fig.add_trace(
            go.Scatter(
                x=band.index,
                y=band["real_value_p90"],
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            ),
            row=r,
            col=c,
        )
        fig.add_trace(
            go.Scatter(
                x=band.index,
                y=band["real_value_p10"],
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor=color.replace(")", ", 0.2)").replace("rgb", "rgba")
                if color.startswith("rgb")
                else color,
                opacity=0.2,
                name=f"{MODEL_LABELS[name]} P10-P90",
                showlegend=False,
                hovertemplate="%{x}: P10=%{y:.4f}<extra></extra>",
            ),
            row=r,
            col=c,
        )
        # Deterministic line
        fig.add_trace(
            go.Scatter(
                x=det.index,
                y=det.values,
                mode="lines",
                line=dict(color=color, width=2),
                name=MODEL_LABELS[name],
                hovertemplate="%{x}: %{y:.4f}<extra>" + MODEL_LABELS[name] + "</extra>",
            ),
            row=r,
            col=c,
        )
        _add_breaks_plotly(fig, r, c)
        fig.update_yaxes(title_text="Real value", row=r, col=c, range=[0, 1.3])
        fig.update_xaxes(title_text="Year", row=r, col=c, range=[1960, 2025])

    ref = next(iter(deterministic_models.values())).ref_year
    fig.update_layout(
        height=800,
        width=1400,
        title_text=f"Moroccan dirham purchasing power, 1960-2025 (rebased to {ref} = 1) — {stochastic.n_sims} Monte Carlo simulations",
        template="plotly_white",
        showlegend=False,
    )
    fig.write_html(out_path, include_plotlyjs="cdn")
    return out_path
