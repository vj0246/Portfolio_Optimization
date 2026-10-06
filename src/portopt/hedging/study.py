"""Hedging study (M6). Calibration uses development data only (prereg hedging.calibration_end)."""

from __future__ import annotations

import json
import logging
from typing import Any

import numpy as np
import pandas as pd

from portopt import metrics as mt
from portopt.config import Prereg
from portopt.data.align import tbill_money_market_yield
from portopt.data.panel import load_panel
from portopt.data.store import load_latest
from portopt.hedging.options import (
    Leg,
    calibrate_multiplier,
    gbm_hedge_error,
    historical_delta_hedge,
    index_returns,
    monthly_tracking,
    option_strategy,
)
from portopt.hedging.overlays import (
    futures_beta_hedge,
    inverse_etf_hedge,
    option_overlay,
    static_derisk,
)
from portopt.research import RUNS

log = logging.getLogger(__name__)
PREMIUM_HAIRCUT = 0.03  # 3% of premium per option trade for the realistic overlay [S]


class PputLegs:
    def __call__(self, mult: float) -> list[Leg]:
        return [Leg("put", 0.95, 1, 1, mult)]


class CllLegs:
    def __init__(self, put_mult: float) -> None:
        self.put_mult = put_mult

    def __call__(self, mult: float) -> list[Leg]:
        return [Leg("put", 0.95, 1, 3, self.put_mult), Leg("call", 1.10, -1, 1, mult)]


def _hedge_stats(
    h: pd.Series, base: pd.Series, mkt: pd.Series, rf: pd.Series, vix: pd.Series
) -> dict[str, float]:
    s = mt.summary(h, rf, mkt)
    down, up = mkt < 0, mkt > 0
    s["downside_beta"] = mt.beta(h[down], mkt[down])
    s["upside_beta"] = mt.beta(h[up], mkt[up])
    s["cost_drag"] = mt.cagr(base) - s["cagr"]
    calm = vix.reindex(h.index) < vix.reindex(h.index).median()
    s["calm_drag"] = mt.cagr(base[calm]) - mt.cagr(h[calm])
    b = mt.summary(base, rf, mkt)
    drag_pct = s["cost_drag"] * 100
    s["mdd_reduction_per_1pct_drag"] = (
        (s["max_dd"] - b["max_dd"]) * 100 / drag_pct if drag_pct > 0 else float("nan")
    )
    s["cvar95_reduction_per_1pct_drag"] = (
        (b["cvar95"] - s["cvar95"]) * 100 / drag_pct if drag_pct > 0 else float("nan")
    )
    return s


def stage_hedging(p: Prereg) -> dict[str, Any]:
    pn = load_panel()
    y = tbill_money_market_yield(load_latest("fred", "DTB3")["DTB3"].dropna())
    vix, vix3m = pn.vol_index["VIX"], pn.vol_index["VIX3M"]
    fit = {"close": pn.spy_close, "div": pn.spy_div, "rf": y, "vix": vix, "vix3m": vix3m}
    cal_end = pd.Timestamp(p.hedging.calibration_end)
    end = pd.Timestamp(p.splits.holdout_end)
    out: dict[str, Any] = {}

    # 1) Calibrate put multiplier on PPUT, call multiplier on CLL (3m put uses the PPUT multiplier)
    pput_start = pd.Timestamp("2007-05-01")
    put_mult, put_fit = calibrate_multiplier(
        fit,
        pn.strategy_index["PPUT"],
        PputLegs(),
        pput_start,
        cal_end,
        np.round(np.arange(0.8, 1.61, 0.01), 2),
    )
    cll_start = pd.Timestamp(vix3m.dropna().index[0]) + pd.Timedelta(days=14)
    call_mult, call_fit = calibrate_multiplier(
        fit,
        pn.strategy_index["CLL"],
        CllLegs(put_mult),
        cll_start,
        cal_end,
        np.round(np.arange(0.3, 1.51, 0.01), 2),
    )
    ppm = _strategy(fit, legs=PputLegs()(put_mult), start=pput_start, end=end)
    cllm = _strategy(fit, legs=CllLegs(put_mult)(call_mult), start=cll_start, end=end)
    oos = slice(pd.Timestamp(p.splits.validation_start), end)
    out["calibration"] = {
        "put_vol_multiplier": put_mult,
        "call_vol_multiplier": call_mult,
        "pput_in_sample": put_fit,
        "pput_out_of_sample": monthly_tracking(
            ppm.loc[oos], index_returns(pn.strategy_index["PPUT"]).loc[oos]
        ),
        "cll_in_sample": call_fit,
        "cll_out_of_sample": monthly_tracking(
            cllm.loc[oos], index_returns(pn.strategy_index["CLL"]).loc[oos]
        ),
        "pput_unit_multiplier_in_sample": monthly_tracking(
            _strategy(fit, legs=PputLegs()(1.0), start=pput_start, end=cal_end),
            index_returns(pn.strategy_index["PPUT"]).loc[pput_start:cal_end],
        ),
    }
    log.info("calibrated put mult %.2f call mult %.2f", put_mult, call_mult)
    pd.DataFrame(
        {
            "pput_model": ppm,
            "pput_index": index_returns(pn.strategy_index["PPUT"]).reindex(ppm.index),
            "cll_model": cllm.reindex(ppm.index),
            "cll_index": index_returns(pn.strategy_index["CLL"]).reindex(ppm.index),
            "spy": pn.returns["SPY"].reindex(ppm.index),
        }
    ).to_parquet(RUNS / "hedging_options.parquet")

    # 2) Delta-hedging: GBM check and historical SPY sweep (rebalance interval x vol input)
    out["gbm"] = {
        str(n): gbm_hedge_error(100, 0.2, 0.0, 0.0, 1 / 12, n, 20_000, p.seed)
        for n in (5, 21, 63, 252)
    }
    sweep: dict[str, Any] = {}
    attrib_frames = {}
    hstart = pd.Timestamp("2007-05-01")
    for vm in (0.9, 1.0):
        for k in (1, 2, 5, 10):
            df = historical_delta_hedge(pn.spy_close, pn.spy_div, y, vix, vm, hstart, end, k, 2.0)
            years = len(df) / mt.PPY
            sweep[f"vix_x{vm}|every_{k}d"] = {
                "pnl_per_year": float(df["total"].sum() / years),
                "daily_pnl_std_ann": float(df["total"].std() * np.sqrt(mt.PPY)),
                **{
                    f"{c}_per_year": float(df[c].sum() / years)
                    for c in ("delta", "gamma", "theta", "vega", "residual", "cost", "financing")
                },
            }
            if vm == 0.9:
                attrib_frames[k] = df
    out["delta_hedge_sweep"] = sweep
    attrib_frames[1].to_parquet(RUNS / "hedging_delta_attrib.parquet")

    # 3) Portfolio overlays on full-sample regime-U paths
    full = pd.read_parquet(RUNS / "full_net_U.parquet")
    rf, mkt, sh = pn.rf, pn.returns["SPY"], pn.returns["SH"]
    ppm_h = _strategy(
        fit,
        legs=PputLegs()(put_mult),
        start=pput_start,
        end=end,
        premium_haircut=PREMIUM_HAIRCUT,
    )
    cll_h = _strategy(
        fit,
        legs=CllLegs(put_mult)(call_mult),
        start=cll_start,
        end=end,
        premium_haircut=PREMIUM_HAIRCUT,
    )
    overlays: dict[str, Any] = {}
    series = {}
    for name in ("equal_weight", "sixty_forty", "erc|252|ewma"):
        base = full[name].dropna()
        r_f, r_m = rf.loc[base.index], mkt.loc[base.index]
        fut, beta = futures_beta_hedge(
            base, r_m, r_f, p.hedging.beta_ewma_lambda, p.hedging.futures_roll_bps_per_quarter
        )
        variants = {
            "unhedged": base,
            "futures_beta_hedge": fut,
            "sh_inverse_etf": inverse_etf_hedge(base, sh.loc[base.index], r_f, beta, 2.0),
            "protective_put": option_overlay(base, ppm_h, mkt, beta),
            "collar": option_overlay(base, cll_h, mkt, beta),
        }
        rows: dict[str, Any] = {}
        for vname, h in variants.items():
            h = h.dropna()
            rows[vname] = _hedge_stats(
                h, base.loc[h.index], r_m.loc[h.index], r_f.loc[h.index], vix
            )
            if vname != "unhedged":
                mix, a = static_derisk(base.loc[h.index], r_f.loc[h.index], mt.cagr(h))
                rows[vname]["static_derisk_equity_share"] = a
                rows[vname]["static_derisk"] = mt.summary(mix, r_f, r_m)
            rows[vname]["crisis"] = {
                w: _window_return(h, a0, b0) for w, (a0, b0) in p.stress_windows.items()
            }
            series[f"{name}|{vname}"] = h
        rows["avg_beta"] = float(beta.mean())
        overlays[name] = rows
    out["overlays"] = overlays
    out["premium_haircut"] = PREMIUM_HAIRCUT
    pd.DataFrame(series).to_parquet(RUNS / "hedging_overlays.parquet")
    (RUNS / "hedging.json").write_text(json.dumps(out, indent=2, default=float))
    return out


def _window_return(h: pd.Series, a: str, b: str) -> float:
    """Compounded return over [a, b]; NaN if the series does not cover the whole window."""
    if h.index[0] > pd.Timestamp(a):
        return float("nan")
    return float(np.prod(1 + h.loc[a:b].to_numpy()) - 1)


def _strategy(
    fit: dict[str, pd.Series],
    legs: list[Leg],
    start: pd.Timestamp,
    end: pd.Timestamp,
    premium_haircut: float = 0.0,
) -> pd.Series:
    return option_strategy(
        fit["close"],
        fit["div"],
        fit["rf"],
        fit["vix"],
        fit["vix3m"],
        legs,
        start,
        end,
        premium_haircut,
    )
