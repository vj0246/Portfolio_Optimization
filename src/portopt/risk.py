"""Covariance estimators on daily returns (T x N arrays, no NaN). Outputs are daily covariances."""

from __future__ import annotations

from typing import Literal

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
CovMethod = Literal["sample", "ewma", "ledoit_wolf_cc", "ledoit_wolf_identity"]


def sample_cov(x: Array) -> Array:
    return np.asarray(np.cov(x, rowvar=False, ddof=1), dtype=np.float64)


def ewma_cov(x: Array, lam: float) -> Array:
    """Zero-mean exponentially weighted covariance (RiskMetrics), weights normalised to sum 1."""
    t = x.shape[0]
    w = lam ** np.arange(t - 1, -1, -1, dtype=np.float64)
    w /= w.sum()
    return np.asarray((x * w[:, None]).T @ x, dtype=np.float64)


def ledoit_wolf_identity(x: Array) -> tuple[Array, float]:
    """Ledoit-Wolf (2004, JMVA) shrinkage toward a scaled identity. Matches sklearn LedoitWolf."""
    t, n = x.shape
    xc = x - x.mean(axis=0)
    s = xc.T @ xc / t
    mu = np.trace(s) / n
    target = mu * np.eye(n)
    d2 = np.sum((s - target) ** 2)
    b2_bar = sum(np.sum((np.outer(r, r) - s) ** 2) for r in xc) / t**2
    b2 = min(b2_bar, d2)
    delta = b2 / d2 if d2 > 0 else 0.0
    return delta * target + (1 - delta) * s, float(delta)


def ledoit_wolf_cc(x: Array) -> tuple[Array, float]:
    """Ledoit-Wolf (2004, JPM "Honey, I shrunk...") shrinkage toward constant correlation.

    Sample covariance uses 1/T as in the paper. Returns (covariance, shrinkage intensity).
    """
    t, n = x.shape
    xc = x - x.mean(axis=0)
    s = xc.T @ xc / t
    var = np.diag(s)
    sd = np.sqrt(var)
    corr = s / np.outer(sd, sd)
    r_bar = (corr.sum() - n) / (n * (n - 1))
    f = r_bar * np.outer(sd, sd)
    np.fill_diagonal(f, var)
    y = xc**2
    pi_mat = y.T @ y / t - s**2
    pi_hat = pi_mat.sum()
    # theta_{ii,ij} = (1/T) sum_t (x_ti^2 - s_ii)(x_ti x_tj - s_ij) = term1_ij - s_ii s_ij
    theta = (xc**3).T @ xc / t - var[:, None] * s
    np.fill_diagonal(theta, 0.0)
    rho_hat = np.trace(pi_mat) + r_bar * np.sum(np.outer(1 / sd, sd) * theta)
    gamma_hat = np.sum((f - s) ** 2)
    kappa = (pi_hat - rho_hat) / gamma_hat if gamma_hat > 0 else 0.0
    delta = float(max(0.0, min(1.0, kappa / t)))
    return delta * f + (1 - delta) * s, delta


def estimate_cov(x: Array, method: CovMethod, ewma_lambda: float = 0.97) -> Array:
    if method == "sample":
        return sample_cov(x)
    if method == "ewma":
        return ewma_cov(x, ewma_lambda)
    if method == "ledoit_wolf_cc":
        return ledoit_wolf_cc(x)[0]
    if method == "ledoit_wolf_identity":
        return ledoit_wolf_identity(x)[0]
    raise ValueError(f"unknown covariance method {method}")


def nearest_psd_factor(cov: Array, floor: float = 1e-12) -> Array:
    """Matrix L with L @ L.T equal to cov after clipping negative eigenvalues (numerical noise)."""
    vals, vecs = np.linalg.eigh((cov + cov.T) / 2)
    return np.asarray(vecs * np.sqrt(np.clip(vals, floor, None)), dtype=np.float64)


def risk_contributions(w: Array, cov: Array) -> Array:
    """Euler risk contributions RC_i = w_i (cov w)_i / sigma_p; they sum to sigma_p."""
    sigma = float(np.sqrt(w @ cov @ w))
    return np.asarray(w * (cov @ w) / sigma, dtype=np.float64)
