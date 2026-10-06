"""Performance and risk metrics on daily simple returns.

Definitions: docs/research/04_validation.md section 2.

Annualisation uses 252 sessions everywhere (D016).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

PPY = 252


def cagr(r: pd.Series) -> float:
    years = len(r) / PPY
    growth = float(np.prod(1.0 + r.to_numpy()))
    return float(growth ** (1.0 / years) - 1.0)


def ann_vol(r: pd.Series) -> float:
    return float(r.std(ddof=1) * np.sqrt(PPY))


def sharpe(r: pd.Series, rf: pd.Series) -> float:
    ex = r - rf.reindex(r.index)
    return float(ex.mean() / ex.std(ddof=1) * np.sqrt(PPY))


def sortino(r: pd.Series, rf: pd.Series) -> float:
    """Mean excess over downside deviation (target 0 on excess), averaged over ALL periods."""
    ex = r - rf.reindex(r.index)
    dd = np.sqrt(np.mean(np.minimum(ex.to_numpy(), 0.0) ** 2))
    return float(ex.mean() / dd * np.sqrt(PPY))


def drawdown(r: pd.Series) -> pd.Series:
    wealth = (1.0 + r).cumprod()
    return wealth / wealth.cummax() - 1.0


def max_drawdown(r: pd.Series) -> tuple[float, int]:
    """(max drawdown as a negative number, longest drawdown duration in sessions)."""
    dd = drawdown(r)
    under = (dd < 0).to_numpy()
    longest = cur = 0
    for u in under:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    return float(dd.min()), longest


def calmar(r: pd.Series) -> float:
    mdd = max_drawdown(r)[0]
    return float(cagr(r) / abs(mdd)) if mdd < 0 else float("nan")


def var_cvar_hist(r: pd.Series, level: float) -> tuple[float, float]:
    """Historical one-day VaR and CVaR at `level` (e.g. 0.95), reported as positive losses."""
    q = float(np.quantile(r, 1.0 - level))
    tail = r[r <= q]
    return -q, float(-tail.mean())


def var_parametric(r: pd.Series, level: float) -> float:
    return float(-(r.mean() + r.std(ddof=1) * stats.norm.ppf(1.0 - level)))


def cornish_fisher_var(r: pd.Series, level: float) -> tuple[float, bool]:
    """Cornish-Fisher VaR and a validity flag: the CF quantile map must be monotone over (0, 1)
    for the sample skewness/kurtosis (Maillard 2012); otherwise the estimate is unreliable."""
    s = float(stats.skew(r))
    k = float(stats.kurtosis(r))  # excess

    def cf(z: np.ndarray) -> np.ndarray:
        out = z + (z**2 - 1) * s / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * s**2 / 36
        return np.asarray(out, dtype=np.float64)

    grid = np.linspace(-4, 4, 801)
    valid = bool(np.all(np.diff(cf(grid)) > 0))
    z = float(cf(np.array([stats.norm.ppf(1.0 - level)]))[0])
    return float(-(r.mean() + r.std(ddof=1) * z)), valid


def beta(r: pd.Series, market: pd.Series) -> float:
    df = pd.concat([r, market], axis=1).dropna()
    c = np.cov(df.iloc[:, 0], df.iloc[:, 1], ddof=1)
    return float(c[0, 1] / c[1, 1])


def summary(
    net: pd.Series,
    rf: pd.Series,
    market: pd.Series,
    gross: pd.Series | None = None,
    turnover: pd.Series | None = None,
) -> dict[str, float]:
    mdd, dur = max_drawdown(net)
    v95, c95 = var_cvar_hist(net, 0.95)
    v99, c99 = var_cvar_hist(net, 0.99)
    cf95, cf_ok = cornish_fisher_var(net, 0.95)
    years = len(net) / PPY
    out = {
        "cagr": cagr(net),
        "vol": ann_vol(net),
        "sharpe": sharpe(net, rf),
        "sortino": sortino(net, rf),
        "max_dd": mdd,
        "dd_duration": float(dur),
        "calmar": calmar(net),
        "var95": v95,
        "cvar95": c95,
        "var99": v99,
        "cvar99": c99,
        "var95_param": var_parametric(net, 0.95),
        "var95_cf": cf95,
        "cf_valid": float(cf_ok),
        "beta_spy": beta(net, market),
        "skew": float(stats.skew(net)),
        "kurtosis": float(stats.kurtosis(net, fisher=False)),
        "years": years,
    }
    if gross is not None:
        out["cost_drag"] = cagr(gross.loc[net.index]) - out["cagr"]
    if turnover is not None:
        out["turnover_ann"] = float(turnover.loc[net.index[0] : net.index[-1]].sum() / years)
    return out
