"""Static HTML report (M7), built only from run artefacts in runs/ (derived outputs, no raw prices).

Deterministic: fixed div ids, no timestamps, so rebuilding from the same artefacts gives the same
bytes. Palette: validated categorical/sequential steps from the dataviz reference (light + dark).
"""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.offline

from portopt import metrics as mt
from portopt.config import ROOT, Prereg
from portopt.research import RUNS

OUT = ROOT / "reports" / "report.html"
LIGHT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
DARK = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"]
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
INK, INK2, MUTED, GRID, AXIS, SURF = (
    "#0b0b0b",
    "#52514e",
    "#898781",
    "#e1e0d9",
    "#c3c2b7",
    "#fcfcfb",
)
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


def label(name: str) -> str:
    return LABEL.get(name.split("|")[0], name)


def _load(name: str) -> Any:
    return json.loads((RUNS / f"{name}.json").read_text())


def _layout(
    fig: go.Figure, title: str, ytitle: str = "", height: int = 380, pct: bool = False
) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": INK}, "x": 0, "xanchor": "left"},
        height=height,
        margin={"l": 56, "r": 16, "t": 48, "b": 40},
        paper_bgcolor=SURF,
        plot_bgcolor=SURF,
        font={
            "family": "system-ui, -apple-system, Segoe UI, sans-serif",
            "color": INK2,
            "size": 12,
        },
        legend={"orientation": "h", "y": -0.15, "x": 0, "font": {"color": INK2}},
        hovermode="x unified",
        hoverlabel={"bgcolor": SURF, "font": {"color": INK}},
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickfont={"color": MUTED})
    fig.update_yaxes(
        gridcolor=GRID,
        zeroline=False,
        linecolor=AXIS,
        tickfont={"color": MUTED},
        title={"text": ytitle, "font": {"color": MUTED}},
        tickformat=".0%" if pct else None,
    )
    return fig


def _div(fig: go.Figure, div_id: str) -> str:
    return str(
        fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            div_id=div_id,
            config={"displaylogo": False, "responsive": True},
        )
    )


def _table(df: pd.DataFrame, fmt: dict[str, str] | None = None, caption: str = "") -> str:
    fmt = fmt or {}
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in [df.index.name or "", *df.columns])
    rows = []
    for idx, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                f = fmt.get(str(c), "{:.2f}")
                cells.append("<td>n/a</td>" if not np.isfinite(v) else f"<td>{f.format(v)}</td>")
            else:
                cells.append(f"<td>{html.escape(str(v))}</td>")
        rows.append(f"<tr><th scope='row'>{html.escape(str(idx))}</th>{''.join(cells)}</tr>")
    cap = f"<caption>{html.escape(caption)}</caption>" if caption else ""
    return f"<div class='tw'><table>{cap}<thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"


PCT = "{:.1%}"
PCT2 = "{:.2%}"
METRIC_COLS = {
    "cagr": "CAGR",
    "vol": "Vol",
    "sharpe": "Sharpe",
    "sortino": "Sortino",
    "max_dd": "Max DD",
    "calmar": "Calmar",
    "cvar95": "CVaR 95 (1d)",
    "beta_spy": "Beta SPY",
    "turnover_ann": "Turnover/yr",
    "cost_drag": "Cost drag",
}
METRIC_FMT = {"CAGR": PCT2, "Vol": PCT2, "Max DD": PCT, "CVaR 95 (1d)": PCT2, "Cost drag": PCT2}


def metrics_table(m: dict[str, dict[str, float]], caption: str) -> str:
    df = pd.DataFrame(m).T
    df.index = [label(i) for i in df.index]
    df.index.name = "Strategy"
    cols = [c for c in METRIC_COLS if c in df.columns]
    return _table(df[cols].rename(columns=METRIC_COLS), METRIC_FMT, caption)


def _lines(
    frame: pd.DataFrame,
    title: str,
    ytitle: str,
    div_id: str,
    pct: bool = False,
    log: bool = False,
    shapes: list[dict[str, Any]] | None = None,
    agg: str = "last",
) -> str:
    if len(frame) > 1500:  # weekly points keep the file small; drawdowns use the weekly minimum
        frame = frame.resample("W-FRI").agg(agg).dropna(how="all")
    fig = go.Figure()
    for i, c in enumerate(frame.columns):
        fig.add_trace(
            go.Scatter(
                x=frame.index,
                y=frame[c],
                name=label(str(c)) if "|" in str(c) or str(c) in LABEL else str(c),
                mode="lines",
                line={"width": 2, "color": LIGHT[i % 8]},
                hovertemplate="%{y:.3f}" if not pct else "%{y:.1%}",
            )
        )
    _layout(fig, title, ytitle, pct=pct)
    if log:
        fig.update_yaxes(type="log", tickformat=None)
    for s in shapes or []:
        fig.add_shape(s)
    return _div(fig, div_id)


def build(p: Prereg) -> Path:
    dev, val, hold, ext, hed = (
        _load(n) for n in ("dev", "validation", "holdout", "extras", "hedging")
    )
    marker = json.loads((RUNS / "holdout_done.json").read_text())
    trials = sum(1 for _ in (RUNS / "trials.jsonl").open())
    sel = dev["selected"]
    names = list(sel.values())
    full = pd.read_parquet(RUNS / "full_net_U.parquet")[names]
    data_hash = hashlib.sha256(
        (ROOT / "data" / "curated" / "returns.parquet").read_bytes()
    ).hexdigest()[:16]
    parts: list[str] = []
    add = parts.append

    # ------------------------------------------------------------------ summary tiles
    hu = hold["metrics"]["U"]
    tiles = [
        (
            "Development PBO",
            f"{dev['pbo']:.2f}",
            "probability the in-sample best config is below median out of sample",
        ),
        (
            "Holdout SPA p-value",
            f"{hold['inference']['U']['_spa_vs_equal_weight']['consistent']:.2f}",
            "H0: no strategy beats 1/N (regime U)",
        ),
        (
            "Holdout Sharpe, 1/N",
            f"{hu['equal_weight']['sharpe']:.2f}",
            "2022-01 to 2026-09, regime U",
        ),
        ("Holdout Sharpe, ERC", f"{hu[sel['erc']]['sharpe']:.2f}", "selected ERC configuration"),
    ]
    add(
        "<section class='tiles'>"
        + "".join(
            f"<div class='tile'><div class='tl'>{html.escape(a)}</div><div class='tv'>{b}</div>"
            f"<div class='ts'>{html.escape(c)}</div></div>"
            for a, b, c in tiles
        )
        + "</section>"
    )

    # ------------------------------------------------------------------ provenance
    add("<h2 id='prov'>Provenance</h2>")
    prov = pd.DataFrame(
        {
            "Value": [
                f"{p.splits.data_start} to {p.splits.holdout_end}",
                dev["period"][1],
                f"{p.splits.validation_start} to {p.splits.validation_end}",
                f"{p.splits.holdout_start} to {p.splits.holdout_end}",
                marker["runs"][0]["git_sha"][:10],
                str(len(marker["runs"])),
                str(trials),
                data_hash,
            ]
        },
        index=[
            "Data window",
            "Development end",
            "Validation",
            "Holdout (pseudo out-of-sample)",
            "Holdout evaluated at commit",
            "Holdout evaluations",
            "Logged trials (all stages)",
            "Curated data hash",
        ],
    )
    prov.index.name = "Item"
    add(_table(prov))
    vr = (ROOT / "docs" / "validation_report.md").read_text()
    n_pass = vr.split("**")[1] if "**" in vr else ""
    add(
        f"<p>Data validation: {html.escape(n_pass)} Failures are documented in decisions D022 (Tiingo key "
        "missing, cross-vendor ETF check pending) and D024 (Coinbase vs Coin Metrics tolerance).</p>"
    )

    # ------------------------------------------------------------------ wealth + drawdown
    add("<h2 id='perf'>Performance, full sample (regime U)</h2>")
    wealth = (1 + full).cumprod()
    shapes = [
        {
            "type": "line",
            "xref": "x",
            "yref": "paper",
            "x0": d,
            "x1": d,
            "y0": 0,
            "y1": 1,
            "line": {"color": AXIS, "width": 1, "dash": "dot"},
        }
        for d in (p.splits.validation_start, p.splits.holdout_start)
    ]
    add(
        _lines(
            wealth,
            "Growth of $1 (log scale); dotted lines mark validation and holdout starts",
            "Wealth",
            "wealth",
            log=True,
            shapes=shapes,
        )
    )
    dd = full.apply(mt.drawdown)
    add(
        _lines(
            dd,
            "Drawdown from running peak (weekly minimum)",
            "Drawdown",
            "drawdown",
            pct=True,
            agg="min",
        )
    )

    for stage, obj in (("Development", dev), ("Validation", val), ("Holdout", hold)):
        add(f"<h3>{stage} {obj['period'][0]} to {obj['period'][1]}</h3>")
        for regime, title in (
            ("U", "Regime U: 10% vol cap, no leverage"),
            ("R", "Regime R: 8% vol target, up to 2x leverage, borrow at T-bill + 50 bp"),
        ):
            m = {n: obj["metrics"][regime][n] for n in names}
            add(metrics_table(m, f"{stage}, {title}"))
        if "none" in obj["metrics"]:
            add(
                metrics_table(obj["metrics"]["none"], f"{stage}, unmanaged benchmarks (no overlay)")
            )

    # ------------------------------------------------------------------ development grid
    add("<h2 id='grid'>Development grid and overfitting</h2>")
    gm = dev["metrics"]["U"]
    rows: dict[str, dict[str, float]] = {}
    for n, m in gm.items():
        if "|" not in n:
            continue
        meth, w, c = n.split("|")
        rows.setdefault(label(meth), {})[f"{w}/{c}"] = m["sharpe"]
    heat = pd.DataFrame(rows).T
    fig = go.Figure(
        go.Heatmap(
            z=heat.values,
            x=heat.columns,
            y=heat.index,
            colorscale=[[i / 6, s] for i, s in enumerate(SEQ)],
            xgap=2,
            ygap=2,
            hovertemplate="%{y} %{x}: Sharpe %{z:.2f}<extra></extra>",
            colorbar={"title": "Sharpe"},
        )
    )
    _layout(fig, "Development net Sharpe by window / covariance estimator (regime U)", height=360)
    fig.update_layout(hovermode="closest")
    add(_div(fig, "grid"))
    heat.index.name = "Method"
    add(_table(heat, caption="Development net Sharpe (table view of the heatmap)"))
    add(
        f"<p>Trials in the development grid: {dev['n_trials']} (effective number {dev['n_eff']:.1f} by eigenvalue "
        f"participation ratio). <b>PBO (CSCV, 16 blocks) = {dev['pbo']:.2f}</b>: the configuration with the best "
        "in-sample Sharpe usually ranks below the median out of sample, so hyperparameter selection by backtest "
        "Sharpe carries little information here.</p>"
    )
    selt = pd.DataFrame(
        {"Selected configuration": list(sel.values())}, index=[label(k) for k in sel]
    )
    selt.index.name = "Method"
    add(_table(selt))

    # ------------------------------------------------------------------ inference
    add("<h2 id='inf'>Statistical inference</h2>")
    stage_specs: list[tuple[str, Any, str | None]] = [
        ("Development", dev, None),
        ("Holdout", hold, "U"),
    ]
    for stage, obj, reg in stage_specs:
        inf = obj["inference"] if reg is None else obj["inference"][reg]
        recs = {}
        for n in names:
            r = inf[n]
            recs[label(n)] = {
                "Sharpe": r["sharpe"],
                "CI low": r["ci95"][0],
                "CI high": r["ci95"][1],
                "PSR(0)": r["psr0"],
                "MinTRL (yrs)": r["min_trl_years"],
                "DSR (N)": r.get("dsr_raw_n", float("nan")),
                "Haircut Sharpe": r["haircut_sharpe"],
                "p vs 1/N": r.get("lw_vs_equal_weight", {}).get("p", float("nan")),
                "p vs 60/40": r.get("lw_vs_sixty_forty", {}).get("p", float("nan")),
            }
        df = pd.DataFrame(recs).T
        df.index.name = "Strategy"
        spa = inf["_spa_vs_equal_weight"]["consistent"]
        add(
            _table(
                df,
                {"MinTRL (yrs)": "{:.1f}"},
                f"{stage}: bootstrap 95% CI, PSR, DSR, Ledoit-Wolf Sharpe-difference p-values; "
                f"Hansen SPA vs 1/N p = {spa:.2f}",
            )
        )

    # ------------------------------------------------------------------ rolling
    add("<h2 id='regime'>Regimes</h2>")
    rf_full = pd.read_parquet(ROOT / "data" / "curated" / "aux.parquet")["rf"]
    ex = full.sub(rf_full.loc[full.index], axis=0)
    roll = (ex.rolling(756).mean() / ex.rolling(756).std() * np.sqrt(252)).dropna()
    add(
        _lines(
            roll[[sel["equal_weight"], sel["sixty_forty"], sel["erc"], sel["min_variance"]]],
            "Rolling 36-month Sharpe",
            "Sharpe",
            "rollsharpe",
        )
    )
    rets = pd.read_parquet(ROOT / "data" / "curated" / "returns.parquet")
    sb = rets["SPY"].rolling(756).corr(rets["IEF"]).dropna().to_frame("SPY vs IEF")
    add(
        _lines(
            sb,
            "Rolling 36-month stock-bond correlation (daily returns)",
            "Correlation",
            "stockbond",
        )
    )

    # ------------------------------------------------------------------ weights + risk contributions
    add("<h2 id='weights'>Weights and risk contributions</h2>")
    for n in (sel["erc"], sel["min_variance"]):
        w = pd.read_parquet(RUNS / f"weights_{n.replace('|', '_')}.parquet")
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
                    mode="lines",
                    line={"width": 0.5, "color": SURF},
                    fillcolor=LIGHT[i],
                    hovertemplate="%{y:.1%}",
                )
            )
        _layout(
            fig, f"{label(n)}: post-trade weights by asset class (regime U)", "Weight", pct=True
        )
        add(_div(fig, f"w_{label(n).replace(' ', '_')}"))
    rc = pd.DataFrame(ext["risk_contrib_avg"])
    rcg = pd.DataFrame(
        {
            k: rc.loc[[a for a in v if a in rc.index]].sum()
            for k, v in CLASSES.items()
            if k != "Cash"
        }
    ).T
    rcg = rcg[[sel["equal_weight"], sel["erc"], sel["min_variance"]]]
    fig = go.Figure()
    for i, c in enumerate(rcg.columns):
        fig.add_trace(
            go.Bar(
                x=rcg.index,
                y=rcg[c],
                name=label(c),
                marker={"color": LIGHT[i]},
                hovertemplate="%{x}: %{y:.1%}<extra>" + label(c) + "</extra>",
            )
        )
    _layout(
        fig,
        "Average share of ex-ante risk by asset class (Euler contributions)",
        "Share of risk",
        pct=True,
    )
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.08, hovermode="closest")
    add(_div(fig, "riskcontrib"))
    rcg.columns = [label(c) for c in rcg.columns]
    rcg.index.name = "Asset class"
    add(_table(rcg, {c: PCT for c in rcg.columns}, "Share of risk (table view)"))

    # ------------------------------------------------------------------ sensitivity
    add("<h2 id='sens'>Cost and rebalancing sensitivity (full sample, regime U)</h2>")
    sens = ext["sensitivity"]
    mults = p.costs_bps_one_way.multipliers
    cs = pd.DataFrame(
        {label(n): [sens[f"{n}@cost{m:g}x"]["sharpe"] for m in mults] for n in names},
        index=[f"{m:g}x" for m in mults],
    )
    cs.index.name = "Cost multiplier"
    add(_table(cs, caption="Net Sharpe by transaction-cost multiplier"))
    rb = pd.DataFrame(
        {
            label(n): {f: sens[f"{n}@{f}"]["sharpe"] for f in ("quarterly", "monthly_band")}
            | {"monthly": sens[f"{n}@cost1x"]["sharpe"]}
            for n in names
        }
    ).T
    rb.index.name = "Strategy"
    add(
        _table(
            rb,
            caption="Net Sharpe by rebalancing rule (monthly_band = trade only if any weight drifts >20%)",
        )
    )
    be = {
        label(k): (
            "never beats 1/N"
            if v is None
            else ("beats 1/N at every multiplier" if v == float("inf") else f"{v:.2f}x")
        )
        for k, v in ext["breakeven_cost_multiplier"].items()
    }
    bet = pd.DataFrame({"Break-even cost multiplier vs 1/N": be})
    bet.index.name = "Strategy"
    add(_table(bet))

    # ------------------------------------------------------------------ stress
    add("<h2 id='stress'>Stress tests</h2>")
    st = pd.DataFrame(
        {w: {label(n): v[n]["return"] for n in names} for w, v in ext["stress"]["U"].items()}
    )
    st.index.name = "Strategy"
    add(
        _table(
            st,
            {c: PCT for c in st.columns},
            "Compounded return in historical stress windows (regime U)",
        )
    )
    sh = pd.DataFrame(ext["synthetic_shocks"])
    sh.index = [label(i) for i in sh.index]
    sh.index.name = "Strategy"
    add(
        _table(
            sh, {c: PCT for c in sh.columns}, "Instant P&L of latest weights under stylised shocks"
        )
    )
    cst = pd.DataFrame(ext["correlation_stress"]).T
    cst.index = [label(i) for i in cst.index]
    cst.index.name = "Strategy"
    add(
        _table(
            cst,
            {c: PCT for c in cst.columns},
            "Ex-ante annual vol of latest weights under covariance stress",
        )
    )

    # ------------------------------------------------------------------ crypto
    add("<h2 id='crypto'>Crypto add-on (core-14 vs core-14 + BTC/ETH)</h2>")
    for regime in ("U", "R"):
        c = ext["crypto"][regime]
        ct = pd.DataFrame(
            {
                label(n): {
                    "Sharpe core": r["core"]["sharpe"],
                    "Sharpe +crypto": r["core_plus_crypto"]["sharpe"],
                    "LW p-value": r["lw_diff"]["p"],
                    "Max DD core": r["core"]["max_dd"],
                    "Max DD +crypto": r["core_plus_crypto"]["max_dd"],
                    "Avg crypto weight": r["avg_crypto_weight"],
                }
                for n, r in c.items()
            }
        ).T
        ct.index.name = "Strategy"
        add(
            _table(
                ct,
                {"Max DD core": PCT, "Max DD +crypto": PCT, "Avg crypto weight": PCT},
                f"Regime {regime}, evaluation from {next(iter(c.values()))['eval_start']} to {p.splits.holdout_end}. "
                "1/N is uncapped (2 of 16 slots are crypto); optimized methods cap each coin at 5%.",
            )
        )

    # ------------------------------------------------------------------ hedging
    add("<h2 id='hedge'>Hedging overlay</h2>")
    cal = hed["calibration"]
    calt = pd.DataFrame(
        {
            k: cal[k]
            for k in (
                "pput_unit_multiplier_in_sample",
                "pput_in_sample",
                "pput_out_of_sample",
                "cll_in_sample",
                "cll_out_of_sample",
            )
        }
    ).T
    calt.index = [
        "PPUT, multiplier 1.0 (dev)",
        f"PPUT, calibrated {cal['put_vol_multiplier']:.2f} (dev)",
        "PPUT, calibrated (2020+)",
        f"CLL, call multiplier {cal['call_vol_multiplier']:.2f} (dev)",
        "CLL, calibrated (2020+)",
    ]
    calt.index.name = "Model vs Cboe index"
    calt = calt.rename(
        columns={
            "te_ann": "Tracking error",
            "mean_diff_ann": "Mean diff / yr",
            "corr_monthly": "Monthly corr",
            "months": "Months",
        }
    )
    add(
        _table(
            calt,
            {"Tracking error": PCT2, "Mean diff / yr": PCT2, "Months": "{:.0f}"},
            "Option model calibration: implied vol = multiplier x VIX (1m) or VIX3M (3m), fitted to match the "
            "index mean return on development data",
        )
    )
    opt = pd.read_parquet(RUNS / "hedging_options.parquet")
    cum = (1 + opt[["pput_model", "pput_index", "spy"]].dropna()).cumprod()
    cum.columns = ["PPUT model", "PPUT index (Cboe)", "SPY total return"]
    add(_lines(cum, "Protective put: model vs Cboe PPUT index", "Growth of $1", "pput", log=True))

    gbm = pd.DataFrame(hed["gbm"]).T[["std_pnl", "derman_kamal"]]
    gbm.index = [f"{i} hedges / month" for i in gbm.index]
    gbm.columns = ["Monte Carlo std of P&L", "Derman-Kamal approximation"]
    gbm.index.name = "Rebalancing"
    add(
        _table(
            gbm,
            {c: "{:.3f}" for c in gbm.columns},
            "Discrete delta-hedging error, short 1-month ATM call on GBM (S=100, vol 20%), per option",
        )
    )
    sw = pd.DataFrame(hed["delta_hedge_sweep"]).T
    sw = sw[
        [
            "pnl_per_year",
            "daily_pnl_std_ann",
            "gamma_per_year",
            "theta_per_year",
            "vega_per_year",
            "delta_per_year",
            "residual_per_year",
            "cost_per_year",
            "financing_per_year",
        ]
    ]
    sw.columns = [
        "Total/yr",
        "Std/yr",
        "Gamma",
        "Theta",
        "Vega",
        "Delta drift",
        "Residual",
        "Hedge cost",
        "Financing",
    ]
    sw.index.name = "Vol input | rebalance"
    add(
        _table(
            sw,
            {c: PCT2 for c in sw.columns},
            "Long 1-month ATM SPY put, delta-hedged: P&L per $1 notional per year and its attribution",
        )
    )
    att = pd.read_parquet(RUNS / "hedging_delta_attrib.parquet")
    comp = att[["gamma", "theta", "vega", "delta", "residual", "cost", "financing"]].cumsum()
    add(
        _lines(
            comp,
            "Cumulative P&L attribution, daily-rebalanced long ATM put (VIX x 0.9)",
            "P&L per $1 notional",
            "attrib",
        )
    )

    ov_rows = {}
    for base, rows_ in hed["overlays"].items():
        for v, s in rows_.items():
            if not isinstance(s, dict):
                continue
            sd = s.get("static_derisk", {})
            ov_rows[f"{label(base)} | {v}"] = {
                "CAGR": s["cagr"],
                "Sharpe": s["sharpe"],
                "Max DD": s["max_dd"],
                "CVaR 95": s["cvar95"],
                "Cost drag": s["cost_drag"],
                "Calm drag": s["calm_drag"],
                "Down beta": s["downside_beta"],
                "Static de-risk Max DD": sd.get("max_dd", float("nan")),
                "Static de-risk CVaR": sd.get("cvar95", float("nan")),
                "GFC": s["crisis"]["gfc"],
                "COVID": s["crisis"]["covid"],
                "2022": s["crisis"]["inflation_2022"],
            }
    ovt = pd.DataFrame(ov_rows).T
    ovt.index.name = "Portfolio | overlay"
    add(
        _table(
            ovt,
            {
                c: PCT2
                if c in ("CAGR", "Cost drag", "Calm drag", "CVaR 95", "Static de-risk CVaR")
                else (PCT if c not in ("Sharpe", "Down beta") else "{:.2f}")
                for c in ovt.columns
            },
            "Hedge overlays vs an equal-CAGR static de-risk mix (stock/cash). A hedge earns its keep only if it "
            f"beats the static mix on drawdown or tail. Option trades pay {hed['premium_haircut']:.0%} of premium "
            "as bid-ask.",
        )
    )
    ovs = pd.read_parquet(RUNS / "hedging_overlays.parquet")
    keep = [c for c in ovs.columns if c.startswith("sixty_forty|")]
    ow = (1 + ovs[keep].dropna()).cumprod()
    ow.columns = [c.split("|")[1] for c in ow.columns]
    add(
        _lines(
            ow,
            "60/40 (regime U) with each hedge overlay, common window",
            "Growth of $1",
            "overlays",
            log=True,
        )
    )

    add(
        "<h2 id='limits'>Limitations</h2><ul>"
        + "".join(f"<li>{html.escape(x)}</li>" for x in LIMITATIONS)
        + "</ul>"
    )
    return _write(p, "\n".join(parts))


LIMITATIONS = [
    "Educational use only; not investment advice. Past and simulated performance does not predict future results.",
    "Holdout is pseudo out-of-sample: its regimes (2022 rate shock, 2025 tariff shock) were publicly known when the "
    "plan was written.",
    "ETF universe is chosen with hindsight about which funds survived; BTC/ETH choice is hindsight-selected, so crypto "
    "is reported only as an add-on.",
    "ETF prices come from the unofficial Yahoo chart API (personal use); the Tiingo cross-vendor check is pending a "
    "key (D022). Crypto prices are Coinbase-specific (D024).",
    "Options are model-priced (Black-Scholes-Merton with a single VIX multiplier per leg); no real chains, no skew "
    "surface. The CLL collar replication fits poorly (call multiplier at its grid bound), so collar results are "
    "low-confidence and likely flattering.",
    "Transaction costs are linear assumptions (2/7/25 bp); no market impact. Taxes ignored.",
    "Futures hedges are modeled from spot + carry with an assumed roll cost; basis risk is not modeled.",
]

CSS = """
:root{--surface:#fcfcfb;--page:#f9f9f7;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;
--border:rgba(11,11,11,.10)}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])){--surface:#1a1a19;--page:#0d0d0d;
--ink:#fff;--ink2:#c3c2b7;--muted:#898781;--grid:#2c2c2a;--border:rgba(255,255,255,.10)}}
:root[data-theme="dark"]{--surface:#1a1a19;--page:#0d0d0d;--ink:#fff;--ink2:#c3c2b7;--grid:#2c2c2a;
--border:rgba(255,255,255,.10)}
body{background:var(--page);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
margin:0;line-height:1.5}
main{max-width:1100px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:20px;margin:40px 0 12px;border-top:1px solid var(--grid);
padding-top:24px}h3{font-size:16px;margin:24px 0 8px;color:var(--ink2)}
p,li{color:var(--ink2);max-width:80ch}.sub{color:var(--muted);margin:0 0 16px}
nav a{color:var(--ink2);margin-right:14px;font-size:14px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:20px 0}
.tile{background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:14px}
.tl{font-size:13px;color:var(--ink2)}.tv{font-size:28px;font-weight:600;margin:4px 0}.ts{font-size:12px;
color:var(--muted)}
.tw{overflow-x:auto;margin:8px 0 20px;background:var(--surface);border:1px solid var(--border);border-radius:8px}
table{border-collapse:collapse;font-size:13px;width:100%;font-variant-numeric:tabular-nums}
caption{text-align:left;padding:10px 12px;color:var(--ink2);font-size:13px}
th,td{padding:6px 10px;border-top:1px solid var(--grid);text-align:right;white-space:nowrap}
th[scope=row],thead th:first-child{text-align:left}thead th{color:var(--muted);font-weight:500}
.js-plotly-plot{background:var(--surface);border:1px solid var(--border);border-radius:8px;margin:8px 0 16px}
"""

DARK_JS = f"""
<script>
(function(){{
  var L={json.dumps(LIGHT)},D={json.dumps(DARK)};
  var mq=window.matchMedia('(prefers-color-scheme: dark)');
  function theme(){{var t=document.documentElement.getAttribute('data-theme');
    return t?t==='dark':mq.matches;}}
  function apply(){{
    var dark=theme();
    var bg=dark?'#1a1a19':'{SURF}', ink=dark?'#ffffff':'{INK}', ink2=dark?'#c3c2b7':'{INK2}',
        grid=dark?'#2c2c2a':'{GRID}', axis=dark?'#383835':'{AXIS}';
    document.querySelectorAll('.js-plotly-plot').forEach(function(g){{
      Plotly.relayout(g,{{paper_bgcolor:bg,plot_bgcolor:bg,'font.color':ink2,'title.font.color':ink,
        'yaxis.gridcolor':grid,'xaxis.linecolor':axis,'yaxis.linecolor':axis,'hoverlabel.bgcolor':bg,
        'hoverlabel.font.color':ink,'legend.font.color':ink2}});
      (g.data||[]).forEach(function(tr,i){{
        var src=dark?D:L, dst=dark?L:D, upd={{}};
        if(tr.line&&tr.line.color){{var k=dst.indexOf(tr.line.color); if(k>=0) upd['line.color']=src[k];
          if(tr.stackgroup) upd['line.color']=bg;}}
        if(tr.fillcolor){{var f=dst.indexOf(tr.fillcolor); if(f>=0) upd['fillcolor']=src[f];}}
        if(tr.marker&&tr.marker.color){{var m=dst.indexOf(tr.marker.color); if(m>=0) upd['marker.color']=src[m];}}
        if(Object.keys(upd).length) Plotly.restyle(g,upd,[i]);
      }});
    }});
  }}
  window.addEventListener('load',function(){{ if(theme()) apply(); }});
  mq.addEventListener('change',apply);
}})();
</script>
"""


def _write(p: Prereg, body: str) -> Path:
    plotly_js = plotly.offline.get_plotlyjs()
    nav = "".join(
        f"<a href='#{a}'>{b}</a>"
        for a, b in [
            ("prov", "Provenance"),
            ("perf", "Performance"),
            ("grid", "Overfitting"),
            ("inf", "Inference"),
            ("regime", "Regimes"),
            ("weights", "Weights"),
            ("sens", "Sensitivity"),
            ("stress", "Stress"),
            ("crypto", "Crypto"),
            ("hedge", "Hedging"),
            ("limits", "Limitations"),
        ]
    )
    doc = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Portfolio Optimization Report</title><style>{CSS}</style>"
        f"<script>{plotly_js}</script></head><body><main>"
        "<h1>Multi-asset portfolio optimization: research report</h1>"
        "<p class='sub'>Educational use only. Not investment advice. Built from run artefacts by "
        "<code>python -m portopt.cli report</code>.</p>"
        f"<nav>{nav}</nav>{body}</main>{DARK_JS}</body></html>"
    )
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(doc)
    return OUT
