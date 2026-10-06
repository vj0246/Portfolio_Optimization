"""Streamlit explorer (M8). Reads ONLY derived artefacts in runs/ (strategy returns, weights, metrics);
never raw vendor prices (D021). Run: uv run streamlit run app/streamlit_app.py
Educational use only. Not investment advice.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

RUNS = Path(__file__).resolve().parents[1] / "runs"
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
LABEL = {
    "equal_weight": "1/N",
    "sixty_forty": "60/40",
    "inverse_vol": "Inverse vol",
    "min_variance": "Min variance",
    "erc": "ERC",
    "hrp": "HRP",
    "max_sharpe": "Max Sharpe",
}
CLASSES = {
    "US equity": ["SPY", "QQQ", "IWM"],
    "Intl equity": ["EFA", "EEM"],
    "Real estate": ["VNQ"],
    "Treasuries": ["TLT", "IEF", "SHY", "TIP"],
    "Credit": ["LQD", "HYG"],
    "Gold": ["GLD"],
    "Commodities": ["DBC"],
    "Cash": ["CASH"],
}


def lab(n: str) -> str:
    return LABEL.get(n.split("|")[0], n)


@st.cache_data
def load_json(name: str) -> Any:
    return json.loads((RUNS / f"{name}.json").read_text())


@st.cache_data
def load_frame(name: str) -> pd.DataFrame:
    return pd.read_parquet(RUNS / f"{name}.parquet")


def line_chart(frame: pd.DataFrame, title: str, log: bool = False, pct: bool = False) -> go.Figure:
    fig = go.Figure()
    for i, c in enumerate(frame.columns):
        fig.add_trace(
            go.Scatter(
                x=frame.index,
                y=frame[c],
                name=lab(str(c)),
                mode="lines",
                line={"width": 2, "color": COLORS[i % 8]},
            )
        )
    fig.update_layout(
        title=title,
        hovermode="x unified",
        height=380,
        margin={"l": 50, "r": 10, "t": 40, "b": 30},
        legend={"orientation": "h", "y": -0.15},
    )
    fig.update_yaxes(type="log" if log else "linear", tickformat=".0%" if pct else None)
    return fig


def metrics_frame(m: dict[str, dict[str, float]]) -> pd.DataFrame:
    cols = {
        "cagr": "CAGR",
        "vol": "Vol",
        "sharpe": "Sharpe",
        "sortino": "Sortino",
        "max_dd": "Max DD",
        "calmar": "Calmar",
        "cvar95": "CVaR95 (1d)",
        "turnover_ann": "Turnover/yr",
    }
    df = pd.DataFrame(m).T[[c for c in cols if c in next(iter(m.values()))]].rename(columns=cols)
    df.index = [lab(i) for i in df.index]
    return df


def main() -> None:
    st.set_page_config(page_title="Portfolio Optimization Explorer", layout="wide")
    st.title("Multi-asset portfolio optimization explorer")
    st.caption("Educational use only. Not investment advice. Reads derived research outputs only.")
    if not (RUNS / "dev.json").exists():
        st.error("No research outputs found. Run the pipeline first (see README).")
        return
    dev = load_json("dev")
    names = list(dev["selected"].values())
    stages = {
        "Development": dev,
        "Validation": load_json("validation"),
        "Holdout": load_json("holdout"),
    }

    c1, c2, c3 = st.columns(3)
    stage = c1.selectbox("Period", [*stages, "Full sample"], index=3)
    regime = c2.selectbox(
        "Risk regime",
        ["U", "R"],
        format_func=lambda r: {
            "U": "U: 10% vol cap, no leverage",
            "R": "R: 8% vol target, up to 2x",
        }[r],
    )
    chosen = c3.multiselect("Strategies", names, default=names, format_func=lab)
    if not chosen:
        st.info("Pick at least one strategy.")
        return

    tab_perf, tab_w, tab_sens, tab_crypto, tab_hedge = st.tabs(
        ["Performance", "Weights", "Sensitivity & stress", "Crypto add-on", "Hedging"]
    )

    with tab_perf:
        full = load_frame(f"full_net_{regime}")[chosen].dropna()
        if stage != "Full sample":
            a, b = stages[stage]["period"]
            full = full.loc[a:b]
            st.dataframe(
                metrics_frame(
                    {n: stages[stage]["metrics"][regime][n] for n in chosen}
                ).style.format(
                    {
                        "CAGR": "{:.2%}",
                        "Vol": "{:.2%}",
                        "Max DD": "{:.1%}",
                        "CVaR95 (1d)": "{:.2%}",
                        "Sharpe": "{:.2f}",
                        "Sortino": "{:.2f}",
                        "Calmar": "{:.2f}",
                        "Turnover/yr": "{:.2f}",
                    }
                )
            )
        wealth = (1 + full).cumprod()
        st.plotly_chart(
            line_chart(wealth, "Growth of $1 (log)", log=True), use_container_width=True
        )
        dd = wealth / wealth.cummax() - 1
        st.plotly_chart(line_chart(dd, "Drawdown", pct=True), use_container_width=True)
        if stage == "Development":
            st.metric("Probability of backtest overfitting (CSCV)", f"{dev['pbo']:.2f}")

    with tab_w:
        pick = st.selectbox("Strategy", chosen, format_func=lab, key="w")
        w = load_frame(f"weights_{pick.replace('|', '_')}")
        g = pd.DataFrame(
            {k: w[[a for a in v if a in w.columns]].sum(axis=1) for k, v in CLASSES.items()}
        )
        fig = go.Figure()
        for i, c in enumerate(g.columns):
            fig.add_trace(
                go.Scatter(
                    x=g.index,
                    y=g[c],
                    name=c,
                    stackgroup="one",
                    fillcolor=COLORS[i],
                    line={"width": 0.5, "color": "white"},
                )
            )
        fig.update_layout(
            title=f"{lab(pick)}: post-trade weights (regime U)", height=420, hovermode="x unified"
        )
        fig.update_yaxes(tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)
        rc = pd.Series(load_json("extras")["risk_contrib_avg"][pick])
        st.bar_chart(rc.rename("Average share of ex-ante risk"))

    with tab_sens:
        ext = load_json("extras")
        mult = st.select_slider(
            "Transaction-cost multiplier", options=[0.0, 1.0, 2.0, 3.0], value=1.0
        )
        sens = pd.DataFrame({lab(n): ext["sensitivity"][f"{n}@cost{mult:g}x"] for n in chosen}).T
        st.dataframe(
            sens[["cagr", "sharpe", "max_dd", "turnover_ann", "cost_drag"]].style.format("{:.3f}")
        )
        st.subheader("Historical stress windows (regime U)")
        stt = pd.DataFrame(
            {w_: {lab(n): v[n]["return"] for n in chosen} for w_, v in ext["stress"]["U"].items()}
        )
        st.dataframe(stt.style.format("{:.1%}"))

    with tab_crypto:
        c = load_json("extras")["crypto"][regime]
        ct = pd.DataFrame(
            {
                lab(n): {
                    "Sharpe core": r["core"]["sharpe"],
                    "Sharpe +crypto": r["core_plus_crypto"]["sharpe"],
                    "LW p-value": r["lw_diff"]["p"],
                    "Avg crypto weight": r["avg_crypto_weight"],
                }
                for n, r in c.items()
            }
        ).T
        st.dataframe(ct.style.format("{:.3f}"))
        cn = load_frame(f"crypto_net_{regime}")
        base = st.selectbox(
            "Strategy", [n for n in names if n != "sixty_forty"], format_func=lab, key="c"
        )
        pair = cn[[f"{base}|core", f"{base}|plus"]].dropna()
        pair.columns = ["core-14", "core-14 + BTC/ETH"]
        st.plotly_chart(
            line_chart((1 + pair).cumprod(), "Growth of $1 (log)", log=True),
            use_container_width=True,
        )

    with tab_hedge:
        hed = load_json("hedging")
        ov = load_frame("hedging_overlays")
        base = st.selectbox("Portfolio", list(hed["overlays"]), format_func=lab, key="h")
        cols = [c for c in ov.columns if c.startswith(base + "|")]
        frame = ov[cols].dropna()
        frame.columns = [c.split("|", 2)[-1] for c in frame.columns]
        st.plotly_chart(
            line_chart((1 + frame).cumprod(), "Growth of $1 with hedge overlays (log)", log=True),
            use_container_width=True,
        )
        rows = {
            v: {
                "CAGR": s["cagr"],
                "Max DD": s["max_dd"],
                "CVaR95": s["cvar95"],
                "Cost drag": s["cost_drag"],
                "Static de-risk Max DD": s.get("static_derisk", {}).get("max_dd"),
            }
            for v, s in hed["overlays"][base].items()
            if isinstance(s, dict)
        }
        st.dataframe(pd.DataFrame(rows).T.style.format("{:.2%}", na_rep="n/a"))
        st.caption(
            f"Put vol multiplier {hed['calibration']['put_vol_multiplier']:.2f} x VIX (calibrated to Cboe "
            "PPUT on 2007-2019). Collar results are low-confidence (see report limitations)."
        )


main()
