"""Portfolio construction methods. All return long-only weights summing to 1 (risky sleeve)."""

from __future__ import annotations

import cvxpy as cp
import numpy as np
import scipy.cluster.hierarchy as sch
from scipy.spatial.distance import squareform

from portopt.risk import Array, nearest_psd_factor


def apply_caps(w: Array, caps: Array, max_iter: int = 100) -> Array:
    """Clip weights to caps and redistribute the excess pro rata to uncapped assets (D023)."""
    if caps.sum() < 1 - 1e-12:
        raise ValueError("caps sum below 1: infeasible")
    w = w / w.sum()
    for _ in range(max_iter):
        over = w > caps + 1e-12
        if not over.any():
            break
        excess = float((w[over] - caps[over]).sum())
        w = np.where(over, caps, w)
        free = (~over) & (w < caps - 1e-12)
        base = w[free].sum()
        if base <= 0:
            w[free] += excess / free.sum()
        else:
            w[free] += excess * w[free] / base
    return np.asarray(w, dtype=np.float64)


def equal_weight(n: int) -> Array:
    return np.full(n, 1.0 / n)


def inverse_vol(cov: Array) -> Array:
    iv = 1.0 / np.sqrt(np.diag(cov))
    return np.asarray(iv / iv.sum(), dtype=np.float64)


def _solve(prob: cp.Problem) -> None:
    try:
        prob.solve(solver=cp.CLARABEL)
    except cp.SolverError:
        prob.solve(solver=cp.SCS, eps=1e-9)
    if prob.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
        raise RuntimeError(f"optimizer status {prob.status}")


def min_variance(cov: Array, caps: Array) -> Array:
    n = cov.shape[0]
    f = nearest_psd_factor(cov)
    w = cp.Variable(n)
    prob = cp.Problem(cp.Minimize(cp.sum_squares(f.T @ w)), [cp.sum(w) == 1, w >= 0, w <= caps])
    _solve(prob)
    return _clean(np.asarray(w.value, dtype=np.float64))


def max_sharpe(mu_excess: Array, cov: Array, caps: Array) -> Array | None:
    """Long-only capped max-Sharpe via the homogeneous transform (Cornuejols & Tutuncu).

    Returns None when no capped long-only portfolio has positive expected excess return
    (caller falls back to min-variance, D023).
    """
    if _max_capped_return(mu_excess, caps) <= 1e-12:
        return None
    n = cov.shape[0]
    f = nearest_psd_factor(cov)
    y = cp.Variable(n)
    k = cp.Variable()
    cons = [mu_excess @ y == 1, cp.sum(y) == k, y >= 0, y <= caps * k, k >= 0]
    prob = cp.Problem(cp.Minimize(cp.sum_squares(f.T @ y)), cons)
    _solve(prob)
    return _clean(np.asarray(y.value, dtype=np.float64) / float(k.value))


def _max_capped_return(mu: Array, caps: Array) -> float:
    """max mu'w s.t. sum w = 1, 0 <= w <= caps (greedy fill by descending mu is exact)."""
    left, total = 1.0, 0.0
    for i in np.argsort(-mu):
        take = min(caps[i], left)
        total += take * mu[i]
        left -= take
        if left <= 0:
            break
    return float(total)


def erc(
    cov: Array, budget: Array | None = None, tol: float = 1e-12, max_iter: int = 10_000
) -> Array:
    """Equal (or budgeted) risk contribution by cyclical coordinate descent.

    Algorithm: Griveau-Billion, Richard & Roncalli (2013).

    Solves min 0.5 y'Sy - sum b_i log y_i, then normalises; risk contributions equal b.
    """
    n = cov.shape[0]
    b = np.full(n, 1.0 / n) if budget is None else budget / budget.sum()
    y = 1.0 / np.sqrt(np.diag(cov))
    for _ in range(max_iter):
        y_old = y.copy()
        for i in range(n):
            c = cov[i] @ y - cov[i, i] * y[i]
            y[i] = (-c + np.sqrt(c * c + 4 * cov[i, i] * b[i])) / (2 * cov[i, i])
        if np.max(np.abs(y - y_old)) < tol * np.max(np.abs(y)):
            break
    return np.asarray(y / y.sum(), dtype=np.float64)


def hrp(cov: Array) -> Array:
    """Hierarchical Risk Parity (Lopez de Prado 2016).

    Correlation distance sqrt((1 - rho) / 2), single linkage on the condensed distance matrix
    (PyPortfolioOpt convention), quasi-diagonal order, recursive bisection with inverse-variance
    cluster weights.
    """
    sd = np.sqrt(np.diag(cov))
    corr = np.clip(cov / np.outer(sd, sd), -1.0, 1.0)
    dist = np.sqrt(np.clip((1.0 - corr) / 2.0, 0.0, None))
    np.fill_diagonal(dist, 0.0)
    link = sch.linkage(squareform(dist, checks=False), method="single")
    order = list(sch.leaves_list(link))
    w = np.ones(cov.shape[0])

    def cluster_var(items: list[int]) -> float:
        sub = cov[np.ix_(items, items)]
        iv = 1.0 / np.diag(sub)
        iv /= iv.sum()
        return float(iv @ sub @ iv)

    clusters = [order]
    while clusters:
        nxt = []
        for c in clusters:
            if len(c) <= 1:
                continue
            half = len(c) // 2
            left, right = c[:half], c[half:]
            v_l, v_r = cluster_var(left), cluster_var(right)
            alpha = 1.0 - v_l / (v_l + v_r)
            w[left] *= alpha
            w[right] *= 1.0 - alpha
            nxt += [left, right]
        clusters = nxt
    return np.asarray(w / w.sum(), dtype=np.float64)


def _clean(w: Array) -> Array:
    w = np.clip(w, 0.0, None)
    return np.asarray(w / w.sum(), dtype=np.float64)
