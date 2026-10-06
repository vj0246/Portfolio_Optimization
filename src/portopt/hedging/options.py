"""Model-priced option strategies on SPY (D017): PPUT/CLL replication, calibration, delta hedging.

Volatility input: implied vol = multiplier x Cboe VIX (1-month legs) or VIX3M (3-month legs).
The multiplier absorbs the VIX-to-ATM gap and the average skew at the leg's moneyness; it is
calibrated against the Cboe PPUT (puts) and CLL (calls) indices on development data only.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from portopt.hedging.bsm import Kind, greeks, price


@dataclass(frozen=True)
class Leg:
    kind: Kind
    moneyness: float  # strike / spot at initiation
    sign: int  # +1 long, -1 short
    months: Literal[1, 3]
    vol_mult: float


def third_fridays(sessions: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Monthly expiry dates: third Friday of each month, moved to the prior session if a holiday."""
    months = pd.period_range(sessions[0], sessions[-1] + pd.DateOffset(months=4), freq="M")
    out = []
    for m in months:
        first = m.start_time
        fri = first + pd.Timedelta(days=(4 - first.weekday()) % 7 + 14)
        out.append(fri)
    exp = pd.DatetimeIndex(out)
    pos = sessions.searchsorted(exp, side="right") - 1
    in_range = (pos >= 0) & (exp <= sessions[-1])
    adj = [sessions[int(p)] if ok else e for p, ok, e in zip(pos, in_range, exp, strict=True)]
    return pd.DatetimeIndex(adj)


def dividend_yield(close: pd.Series, div: pd.Series) -> pd.Series:
    """Trailing 252-session dividend yield (continuous approx)."""
    return (div.rolling(252, min_periods=200).sum() / close).bfill().fillna(0.015)


def option_strategy(
    close: pd.Series,
    div: pd.Series,
    rf_yield: pd.Series,
    vix: pd.Series,
    vix3m: pd.Series,
    legs: list[Leg],
    start: pd.Timestamp,
    end: pd.Timestamp,
    premium_haircut: float = 0.0,
) -> pd.Series:
    """Daily returns of 'u units of SPY (dividends reinvested) + u options per leg', PPUT/CLL style.

    Each leg rolls at its expiry (third Friday). On any roll date the unit count is reset so the
    option count per leg equals the index units: u = V / (S + sum(sign * P_leg)). Options are
    marked to model daily. premium_haircut charges a fraction of |premium| per option trade.
    """
    idx = pd.DatetimeIndex(close.loc[start:end].index)
    s = close.loc[idx].to_numpy()
    d = div.reindex(idx).fillna(0.0).to_numpy()
    q = dividend_yield(close, div).reindex(idx).to_numpy()
    r = np.log1p(rf_yield.reindex(idx).ffill().to_numpy())
    vol = {
        1: vix.reindex(idx).ffill().to_numpy() / 100.0,
        3: vix3m.reindex(idx).ffill().to_numpy() / 100.0,
    }
    expiries = third_fridays(pd.DatetimeIndex(close.index))
    exp_set = set(expiries)
    n = len(legs)
    strike = np.zeros(n)
    expiry: list[pd.Timestamp | None] = [None] * n

    def next_expiry(t: pd.Timestamp, months: int) -> pd.Timestamp:
        """1-month legs: next monthly expiry. 3-month legs: next quarterly-cycle expiry
        (Mar/Jun/Sep/Dec), as in the Cboe collar methodology for CLL puts."""
        future = expiries[expiries > t]
        return future[0] if months == 1 else future[future.month.isin([3, 6, 9, 12])][0]

    def leg_price(j: int, i: int) -> float:
        e = expiry[j]
        assert e is not None
        tau = max((e - idx[i]).days, 0) / 365.0
        lg = legs[j]
        return float(
            price(lg.kind, s[i], strike[j], tau, r[i], q[i], lg.vol_mult * vol[lg.months][i])
        )

    # initialise on the first session: open every leg
    for j, lg in enumerate(legs):
        strike[j] = lg.moneyness * s[0]
        expiry[j] = next_expiry(idx[0], lg.months)
    prices = np.array([leg_price(j, 0) for j in range(n)])
    signs = np.array([lg.sign for lg in legs], dtype=float)
    v = 1.0
    cost0 = premium_haircut * float(np.abs(prices).sum())
    u = v / (s[0] + float(signs @ prices) + cost0)
    out = np.zeros(len(idx))
    for i in range(1, len(idx)):
        t = idx[i]
        rolling = []
        for j in range(n):
            e = expiry[j]
            assert e is not None
            prices[j] = leg_price(j, i)  # intrinsic value at expiry
            if t >= e:
                rolling.append(j)
        v_new = u * (s[i] + d[i] + float(signs @ prices))
        out[i] = v_new / v - 1.0
        v = v_new
        if rolling or t in exp_set:
            for j in rolling:
                strike[j] = legs[j].moneyness * s[i]
                expiry[j] = next_expiry(t, legs[j].months)
                prices[j] = leg_price(j, i)
            cost = premium_haircut * u * float(np.abs(prices[rolling]).sum()) if rolling else 0.0
            v -= cost
            u = v / (s[i] + float(signs @ prices))
        else:
            # dividends are reinvested in the index: keep value, adjust units
            u = v / (s[i] + float(signs @ prices))
    return pd.Series(out[1:], index=idx[1:])


def index_returns(level: pd.Series) -> pd.Series:
    return level / level.shift(1) - 1.0


def monthly_tracking(model: pd.Series, index: pd.Series) -> dict[str, float]:
    """Tracking statistics between model and index daily returns, compared at month frequency."""
    both = pd.concat([model, index], axis=1, keys=["m", "i"]).dropna()
    mo = (1 + both).resample("ME").prod() - 1
    diff = mo["m"] - mo["i"]
    return {
        "te_ann": float(diff.std(ddof=1) * np.sqrt(12)),
        "mean_diff_ann": float(diff.mean() * 12),
        "corr_monthly": float(np.corrcoef(mo["m"], mo["i"])[0, 1]),
        "months": float(len(mo)),
    }


def calibrate_multiplier(
    fit: dict[str, pd.Series],
    target: pd.Series,
    make_legs: Callable[[float], list[Leg]],
    start: pd.Timestamp,
    end: pd.Timestamp,
    grid: np.ndarray,
) -> tuple[float, dict[str, float]]:
    """Grid-search the vol multiplier so the model's mean monthly return matches the index (D026).

    Matching the mean prices the average cost of the options correctly. Tracking error (roll timing,
    11am strikes, VWAP fills, listed-strike rounding) is reported as a diagnostic, not fitted.
    """
    best = (np.inf, float("nan"))
    tgt = index_returns(target).loc[start:end]
    for mult in grid:
        model = option_strategy(
            fit["close"],
            fit["div"],
            fit["rf"],
            fit["vix"],
            fit["vix3m"],
            make_legs(mult),
            start,
            end,
        )
        both = pd.concat([model, tgt], axis=1, keys=["m", "i"]).dropna()
        mo = (1 + both).resample("ME").prod() - 1
        sse = abs(float((mo["m"] - mo["i"]).mean()))
        if sse < best[0]:
            best = (sse, float(mult))
    mult = best[1]
    model = option_strategy(
        fit["close"], fit["div"], fit["rf"], fit["vix"], fit["vix3m"], make_legs(mult), start, end
    )
    return mult, monthly_tracking(model, tgt)


# ---------------------------------------------------------------- delta hedging


def gbm_hedge_error(
    s0: float, sigma: float, r: float, q: float, t: float, n_steps: int, n_paths: int, seed: int
) -> dict[str, float]:
    """Discrete delta hedge of a SHORT ATM call on GBM (true vol = implied vol, no costs).

    Returns the std of terminal hedged P&L and the Derman-Kamal approximation
    sqrt(pi/4) * vega * sigma / sqrt(N).
    """
    rng = np.random.default_rng(seed)
    dt = t / n_steps
    k = s0
    s = np.full(n_paths, s0)
    c0 = float(price("call", s0, k, t, r, q, sigma))
    delta = greeks("call", s, k, t, r, q, sigma)["delta"]
    cash = c0 - delta * s
    for i in range(1, n_steps + 1):
        z = rng.standard_normal(n_paths)
        s = s * np.exp((r - q - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * z)
        cash = cash * np.exp(r * dt) + delta * s * (np.exp(q * dt) - 1)
        tau = t - i * dt
        new_delta = (
            greeks("call", s, k, tau, r, q, sigma)["delta"]
            if i < n_steps
            else np.where(s > k, 1.0, 0.0)
        )
        cash -= (new_delta - delta) * s
        delta = new_delta
    pnl = cash + delta * s - np.maximum(s - k, 0.0)
    vega0 = float(greeks("call", s0, k, t, r, q, sigma)["vega"])
    return {
        "std_pnl": float(pnl.std(ddof=1)),
        "mean_pnl": float(pnl.mean()),
        "derman_kamal": float(np.sqrt(np.pi / 4) * vega0 * sigma / np.sqrt(n_steps)),
        "premium": c0,
    }


def historical_delta_hedge(
    close: pd.Series,
    div: pd.Series,
    rf_yield: pd.Series,
    vix: pd.Series,
    vol_mult: float,
    start: pd.Timestamp,
    end: pd.Timestamp,
    rebalance_every: int,
    cost_bps: float,
) -> pd.DataFrame:
    """LONG 1-month ATM SPY put, delta-hedged with SPY every `rebalance_every` sessions, rolled at
    third-Friday expiries. Per-session P&L per $1 of underlying notional at each roll, attributed to
    delta (unhedged drift), gamma, theta, vega, residual, hedge cost and financing."""
    idx = pd.DatetimeIndex(close.loc[start:end].index)
    s = close.loc[idx].to_numpy()
    d = div.reindex(idx).fillna(0.0).to_numpy()
    q = dividend_yield(close, div).reindex(idx).to_numpy()
    r = np.log1p(rf_yield.reindex(idx).ffill().to_numpy())
    sig = vol_mult * vix.reindex(idx).ffill().to_numpy() / 100.0
    expiries = third_fridays(pd.DatetimeIndex(close.index))
    rows = []
    k = s[0]
    exp = expiries[expiries > idx[0]][0]
    notional = 1.0 / s[0]
    tau = (exp - idx[0]).days / 365.0
    g = greeks("put", s[0], k, tau, r[0], q[0], sig[0])
    h = float(g["delta"]) * notional  # shares held short = option delta (hedge -delta)
    since = 0
    for i in range(1, len(idx)):
        days = (idx[i] - idx[i - 1]).days
        tau0 = max((exp - idx[i - 1]).days, 0) / 365.0
        tau1 = max((exp - idx[i]).days, 0) / 365.0
        g0 = {
            kk: float(vv)
            for kk, vv in greeks(
                "put", s[i - 1], k, max(tau0, 1e-6), r[i - 1], q[i - 1], sig[i - 1]
            ).items()
        }
        v0 = float(price("put", s[i - 1], k, tau0, r[i - 1], q[i - 1], sig[i - 1]))
        v1 = float(price("put", s[i], k, tau1, r[i], q[i], sig[i]))
        ds, dsig = s[i] - s[i - 1], sig[i] - sig[i - 1]
        dv = notional * (v1 - v0)
        hedge = -h * (ds + d[i])  # short h shares: lose price change and pay dividends
        fin = (h * s[i - 1] - notional * v0) * r[i - 1] * days / 365.0
        delta_pnl = (notional * g0["delta"] - h) * ds
        gamma_pnl = notional * 0.5 * g0["gamma"] * ds**2
        theta_pnl = notional * g0["theta"] * days / 365.0
        vega_pnl = notional * g0["vega"] * dsig
        resid = dv - notional * g0["delta"] * ds - gamma_pnl - theta_pnl - vega_pnl
        cost = 0.0
        since += 1
        rolled = idx[i] >= exp
        if rolled:
            k = s[i]
            exp = expiries[expiries > idx[i]][0]
            notional = 1.0 / s[i]
            since = rebalance_every  # force a hedge reset at the roll
        if since >= rebalance_every:
            tau_new = max((exp - idx[i]).days, 0) / 365.0
            new_h = (
                float(greeks("put", s[i], k, max(tau_new, 1e-6), r[i], q[i], sig[i])["delta"])
                * notional
            )
            cost = abs(new_h - h) * s[i] * cost_bps / 1e4
            h = new_h
            since = 0
        total = dv + hedge + fin - cost
        rows.append(
            {
                "date": idx[i],
                "total": total,
                "delta": delta_pnl,
                "gamma": gamma_pnl,
                "theta": theta_pnl,
                "vega": vega_pnl,
                "residual": resid,
                "cost": -cost,
                "financing": fin,
                "rolled": rolled,
            }
        )
    return pd.DataFrame(rows).set_index("date")
