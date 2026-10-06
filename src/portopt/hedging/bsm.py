"""Black-Scholes-Merton European option price and Greeks with continuous dividend yield q.

Inputs broadcast (numpy). T in years, sigma annualised. theta is per year (divide by 365 per day).
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import norm

Kind = Literal["call", "put"]
F = NDArray[np.float64]


def _d1d2(
    s: ArrayLike, k: ArrayLike, t: ArrayLike, r: ArrayLike, q: ArrayLike, sigma: ArrayLike
) -> tuple[F, F]:
    s_, k_, t_, sig = (np.asarray(x, dtype=np.float64) for x in (s, k, t, sigma))
    r_, q_ = np.asarray(r, dtype=np.float64), np.asarray(q, dtype=np.float64)
    vol_t = sig * np.sqrt(t_)
    d1 = (np.log(s_ / k_) + (r_ - q_ + 0.5 * sig**2) * t_) / vol_t
    return d1, d1 - vol_t


def price(
    kind: Kind,
    s: ArrayLike,
    k: ArrayLike,
    t: ArrayLike,
    r: ArrayLike,
    q: ArrayLike,
    sigma: ArrayLike,
) -> F:
    s_, k_, t_ = (np.asarray(x, dtype=np.float64) for x in (s, k, t))
    r_, q_ = np.asarray(r, dtype=np.float64), np.asarray(q, dtype=np.float64)
    intrinsic = np.maximum(s_ - k_, 0.0) if kind == "call" else np.maximum(k_ - s_, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1, d2 = _d1d2(s_, k_, np.maximum(t_, 1e-12), r_, q_, sigma)
        df_q, df_r = np.exp(-q_ * t_), np.exp(-r_ * t_)
        if kind == "call":
            val = s_ * df_q * norm.cdf(d1) - k_ * df_r * norm.cdf(d2)
        else:
            val = k_ * df_r * norm.cdf(-d2) - s_ * df_q * norm.cdf(-d1)
    return np.asarray(np.where(t_ <= 0, intrinsic, val), dtype=np.float64)


def greeks(
    kind: Kind,
    s: ArrayLike,
    k: ArrayLike,
    t: ArrayLike,
    r: ArrayLike,
    q: ArrayLike,
    sigma: ArrayLike,
) -> dict[str, F]:
    s_, k_, t_, sig = (np.asarray(x, dtype=np.float64) for x in (s, k, t, sigma))
    r_, q_ = np.asarray(r, dtype=np.float64), np.asarray(q, dtype=np.float64)
    d1, d2 = _d1d2(s_, k_, t_, r_, q_, sig)
    df_q, df_r = np.exp(-q_ * t_), np.exp(-r_ * t_)
    pdf = norm.pdf(d1)
    gamma = df_q * pdf / (s_ * sig * np.sqrt(t_))
    vega = s_ * df_q * pdf * np.sqrt(t_)
    common = -s_ * df_q * pdf * sig / (2 * np.sqrt(t_))
    if kind == "call":
        delta = df_q * norm.cdf(d1)
        theta = common - r_ * k_ * df_r * norm.cdf(d2) + q_ * s_ * df_q * norm.cdf(d1)
    else:
        delta = -df_q * norm.cdf(-d1)
        theta = common + r_ * k_ * df_r * norm.cdf(-d2) - q_ * s_ * df_q * norm.cdf(-d1)
    return {"delta": delta, "gamma": gamma, "vega": vega, "theta": theta}
