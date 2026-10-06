"""Walk-forward backtest engine (D014, D011, D023).

Two stages so that expensive optimisation is shared across regimes and cost multipliers:
1. compute_targets: risky-sleeve weights at each signal date using data up to and including that
   session's close only.
2. simulate: daily loop. Trades execute at the close of the session AFTER the signal; the vol
   overlay, turnover cap, transaction costs, cash accrual and borrowing are applied here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

from portopt import optimize as opt
from portopt.config import Window
from portopt.risk import Array, CovMethod, estimate_cov, ewma_cov

Method = Literal[
    "equal_weight", "sixty_forty", "inverse_vol", "min_variance", "erc", "hrp", "max_sharpe"
]
Rebalance = Literal["monthly", "quarterly", "monthly_band"]
MIN_HISTORY = 252
OVERLAY_HISTORY = 504


@dataclass(frozen=True)
class StrategySpec:
    method: Method
    window: Window = 252
    cov: CovMethod = "sample"

    @property
    def name(self) -> str:
        if self.method in ("equal_weight", "sixty_forty"):
            return self.method
        return f"{self.method}|{self.window}|{self.cov}"


@dataclass(frozen=True)
class SimConfig:
    regime: Literal["U", "R", "none"] = "U"
    vol_level: float = 0.10  # cap in U, target in R
    leverage_cap: float = 1.0
    borrow_spread_bps: float = 0.0
    overlay_lambda: float = 0.97
    deadband: float = 0.15
    turnover_cap: float = 0.50
    cost_multiplier: float = 1.0
    band: float = 0.20  # relative drift band for monthly_band


@dataclass
class Targets:
    spec: StrategySpec
    weights: pd.DataFrame  # index = signal dates, columns = assets (risky sleeve, sums to 1)
    fallbacks: int = 0


@dataclass
class Result:
    name: str
    net: pd.Series
    gross: pd.Series
    weights: pd.DataFrame  # post-trade weights at each execution (risky assets + "CASH")
    turnover: pd.Series
    costs: pd.Series
    scale: pd.Series
    meta: dict[str, float] = field(default_factory=dict)


def signal_dates(
    index: pd.DatetimeIndex, freq: Rebalance, first_allowed: pd.Timestamp
) -> pd.DatetimeIndex:
    """Last session of each month (or quarter) from first_allowed on, excluding the last session."""
    s = pd.Series(index, index=index)
    last = s.groupby([index.year, index.month]).max()
    dates = pd.DatetimeIndex(last.to_numpy())
    if freq == "quarterly":
        dates = dates[dates.month.isin([3, 6, 9, 12])]
    dates = dates[(dates >= first_allowed) & (dates < index[-1])]
    return dates


def _risky_weights(
    spec: StrategySpec, x: Array, cols: list[str], caps: Array, ewma_lambda: float
) -> tuple[Array, bool]:
    n = x.shape[1]
    if spec.method == "equal_weight":
        return opt.equal_weight(n), False
    if spec.method == "sixty_forty":
        w = np.zeros(n)
        w[cols.index("SPY")], w[cols.index("IEF")] = 0.6, 0.4
        return w, False
    cov = estimate_cov(x, spec.cov, ewma_lambda)
    if spec.method == "inverse_vol":
        return opt.apply_caps(opt.inverse_vol(cov), caps), False
    if spec.method == "min_variance":
        return opt.min_variance(cov, caps), False
    if spec.method == "erc":
        return opt.apply_caps(opt.erc(cov), caps), False
    if spec.method == "hrp":
        return opt.apply_caps(opt.hrp(cov), caps), False
    if spec.method == "max_sharpe":
        ms = opt.max_sharpe(x.mean(axis=0), cov, caps)
        if ms is None:
            return opt.min_variance(cov, caps), True
        return ms, False
    raise ValueError(spec.method)


def compute_targets(
    spec: StrategySpec,
    excess: pd.DataFrame,
    caps: Array,
    freq: Rebalance = "monthly",
    ewma_lambda: float = 0.97,
    end: pd.Timestamp | None = None,
) -> Targets:
    """Risky weights at each signal date from EXCESS returns up to that date (inclusive).

    excess must contain no NaN. Methods use the trailing window (or all history if expanding).
    """
    if excess.isna().any().any():
        raise ValueError("excess returns contain NaN")
    idx = pd.DatetimeIndex(excess.index)
    if end is not None:
        idx = idx[idx <= end]
    dates = signal_dates(idx, freq, idx[MIN_HISTORY - 1])
    arr = excess.to_numpy()
    cols = list(excess.columns)
    out = np.empty((len(dates), len(cols)))
    fallbacks = 0
    for k, d in enumerate(dates):
        i = _pos(idx, d) + 1  # rows [0, i) are known at the close of d
        lo = 0 if spec.window == "expanding" else max(0, i - int(spec.window))
        w, fb = _risky_weights(spec, arr[lo:i], cols, caps, ewma_lambda)
        out[k] = w
        fallbacks += int(fb)
    return Targets(spec, pd.DataFrame(out, index=dates, columns=cols), fallbacks)


def simulate(
    targets: Targets,
    returns: pd.DataFrame,
    rf: pd.Series,
    cost_bps: Array,
    cfg: SimConfig,
    freq: Rebalance = "monthly",
    start: pd.Timestamp | None = None,
    end: pd.Timestamp | None = None,
) -> Result:
    """Daily simulation from the first execution date to end (inclusive)."""
    idx = pd.DatetimeIndex(returns.index)
    if end is not None:
        idx = idx[idx <= end]
    r = returns.loc[idx].to_numpy()
    rf_a = rf.reindex(idx).to_numpy()
    days = np.r_[1, np.diff(idx.values).astype("timedelta64[D]").astype(int)]
    excess = returns.loc[idx].to_numpy() - rf_a[:, None]
    sig = targets.weights.loc[targets.weights.index.isin(idx)]
    if start is not None:
        sig = sig.loc[sig.index >= start]
    exec_pos = {_pos(idx, d) + 1: d for d in sig.index if _pos(idx, d) + 1 < len(idx)}
    first = min(exec_pos)
    n = r.shape[1]
    w = np.zeros(n)  # before the first trade the portfolio is all cash
    cash = 1.0
    c = cost_bps / 1e4 * cfg.cost_multiplier
    k_prev: float | None = None
    net, gross, to_s, cost_s, scale_s, w_rows, w_dates = [], [], [], [], [], [], []
    for t in range(first, len(idx)):
        borrow = cfg.borrow_spread_bps / 1e4 * days[t] / 360.0 if cash < 0 else 0.0
        rp = float(w @ r[t]) + cash * (rf_a[t] + borrow)
        g = 1.0 + rp
        w = w * (1.0 + r[t]) / g
        cash = cash * (1.0 + rf_a[t] + borrow) / g
        cost = 0.0
        if t in exec_pos:
            wr = sig.loc[exec_pos[t]].to_numpy()
            k = _scale(wr, excess[:t], cfg, k_prev)  # rows < t: known at the signal close (t-1)
            k_prev = k
            target = k * wr
            delta = target - w
            turnover = 0.5 * float(np.abs(delta).sum())
            skip = freq == "monthly_band" and w.sum() > 0 and _within_band(w, target, cfg.band)
            if skip:
                delta[:] = 0.0
                turnover = 0.0
            elif turnover > cfg.turnover_cap and w.sum() > 0:
                delta *= cfg.turnover_cap / turnover
                turnover = cfg.turnover_cap
            cost = float(c @ np.abs(delta))
            w = w + delta
            cash = 1.0 - w.sum()
            to_s.append(turnover)
            cost_s.append(cost)
            scale_s.append(k)
            w_rows.append(np.r_[w, cash])
            w_dates.append(idx[t])
        gross.append(rp)
        net.append((1.0 + rp) * (1.0 - cost) - 1.0)
    out_idx = idx[first:]
    cols = [*returns.columns, "CASH"]
    return Result(
        name=targets.spec.name,
        net=pd.Series(net, index=out_idx, name=targets.spec.name),
        gross=pd.Series(gross, index=out_idx, name=targets.spec.name),
        weights=pd.DataFrame(w_rows, index=pd.DatetimeIndex(w_dates), columns=cols),
        turnover=pd.Series(to_s, index=pd.DatetimeIndex(w_dates)),
        costs=pd.Series(cost_s, index=pd.DatetimeIndex(w_dates)),
        scale=pd.Series(scale_s, index=pd.DatetimeIndex(w_dates)),
        meta={"fallbacks": float(targets.fallbacks)},
    )


def _pos(idx: pd.DatetimeIndex, d: pd.Timestamp) -> int:
    i = int(idx.searchsorted(d))
    if i >= len(idx) or idx[i] != d:
        raise KeyError(d)
    return i


def _within_band(w: Array, target: Array, band: float) -> bool:
    held = target > 1e-9
    rel = np.abs(w[held] - target[held]) / target[held]
    return bool(rel.max() <= band) and bool(np.all(w[~held] <= 1e-9))


def _scale(w: Array, hist_excess: Array, cfg: SimConfig, k_prev: float | None) -> float:
    """Vol-overlay scale from an EWMA covariance of history known at the signal close."""
    if cfg.regime == "none":
        return 1.0
    x = hist_excess[-OVERLAY_HISTORY:]
    sigma = float(np.sqrt(w @ ewma_cov(x, cfg.overlay_lambda) @ w * 252))
    raw = cfg.vol_level / sigma if sigma > 0 else cfg.leverage_cap
    k = min(1.0 if cfg.regime == "U" else cfg.leverage_cap, raw)
    k = min(k, cfg.leverage_cap)
    if k_prev is not None and abs(k / k_prev - 1.0) < cfg.deadband:
        return k_prev
    return k
