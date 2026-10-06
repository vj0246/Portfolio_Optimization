"""Portfolio-level hedge overlays and the static de-risk benchmark (D017)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def ewma_beta(port: pd.Series, mkt: pd.Series, lam: float) -> pd.Series:
    """EWMA beta of port on mkt using data up to and including each day (zero-mean RiskMetrics)."""
    cov = (port * mkt).ewm(alpha=1 - lam, adjust=True).mean()
    var = (mkt * mkt).ewm(alpha=1 - lam, adjust=True).mean()
    return cov / var


def _monthly_hold(beta: pd.Series) -> pd.Series:
    """Beta known at each month-end close, held through the next month (applied from next day)."""
    idx = pd.DatetimeIndex(beta.index)
    month_end = pd.Series(idx, index=idx).groupby([idx.year, idx.month]).transform("max") == idx
    held = beta.where(month_end).ffill().shift(1)
    return held


def futures_beta_hedge(
    port: pd.Series, mkt: pd.Series, rf: pd.Series, lam: float, roll_bps_per_quarter: float
) -> tuple[pd.Series, pd.Series]:
    """Short modeled index futures sized to the portfolio's EWMA beta, reset monthly.

    Short future excess return = -(mkt total return - rf) (cost of carry: F = S e^{(r - q) T}).
    Roll cost: roll_bps_per_quarter on the hedge notional, accrued daily.
    """
    ex_p, ex_m = port - rf, mkt - rf
    beta = _monthly_hold(ewma_beta(ex_p, ex_m, lam)).fillna(0.0)
    roll = beta.abs() * roll_bps_per_quarter / 1e4 * 4 / 252
    return port - beta * ex_m - roll, beta


def inverse_etf_hedge(
    port: pd.Series, inv: pd.Series, rf: pd.Series, beta: pd.Series, cost_bps: float
) -> pd.Series:
    """Same notional as the futures hedge but held in a -1x daily-reset ETF (e.g. SH), funded at rf.

    Uses real SH prices, so daily-reset decay, fees and tracking error are embedded.
    """
    trade = beta.diff().abs().fillna(beta.abs())
    return port + beta * (inv - rf) - trade * cost_bps / 1e4


def option_overlay(
    port: pd.Series, strat: pd.Series, index: pd.Series, beta: pd.Series
) -> pd.Series:
    """Add an option overlay sized to beta: port + beta * (option-strategy return - index return).

    strat is the model PPUT/collar return on 1 unit of index; (strat - index) approximates the
    sleeve's return per $ of index notional (approximation [S]; exact for small option weights).
    """
    return (port + beta * (strat - index).reindex(port.index)).dropna()


def static_derisk(port: pd.Series, rf: pd.Series, target_cagr: float) -> tuple[pd.Series, float]:
    """Daily-rebalanced mix a*port + (1-a)*rf with the same CAGR as target (Israelov method)."""
    years = len(port) / 252

    def cagr(a: float) -> float:
        return float(
            np.prod(1 + a * port.to_numpy() + (1 - a) * rf.reindex(port.index).to_numpy())
            ** (1 / years)
            - 1
        )

    lo, hi = 0.0, 1.0
    if target_cagr <= cagr(lo):
        a = 0.0
    elif target_cagr >= cagr(hi):
        a = 1.0
    else:
        for _ in range(100):
            mid = (lo + hi) / 2
            if cagr(mid) < target_cagr:
                lo = mid
            else:
                hi = mid
        a = (lo + hi) / 2
    return a * port + (1 - a) * rf.reindex(port.index), a
