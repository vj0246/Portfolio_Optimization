"""Statistical inference for backtests (D015). Per-period (daily) Sharpe ratios unless noted."""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from arch.bootstrap import SPA, StationaryBootstrap, optimal_block_length
from scipy import stats

from portopt.metrics import PPY

EULER_GAMMA = 0.5772156649015329


def _moments(x: np.ndarray) -> tuple[float, float, float]:
    """(per-period Sharpe, skewness, kurtosis [non-excess])."""
    return (
        float(x.mean() / x.std(ddof=1)),
        float(stats.skew(x)),
        float(stats.kurtosis(x, fisher=False)),
    )


def sr_variance(sr: float, t: int, skew: float, kurt: float) -> float:
    """Asymptotic variance of the per-period Sharpe ratio, non-normal IID returns (Opdyke 2007).

    Same form as Lopez de Prado, Lipton & Zoonekynd (2025): (1 - g3 SR + (g4 - 1)/4 SR^2) / T.
    """
    return float((1 - skew * sr + (kurt - 1) / 4 * sr**2) / t)


def sharpe_se(excess: np.ndarray) -> float:
    """Standard error of the observed per-period Sharpe ratio."""
    sr, g3, g4 = _moments(excess)
    return float(np.sqrt(sr_variance(sr, len(excess), g3, g4)))


def bootstrap_sharpe_ci(
    excess: np.ndarray, reps: int, seed: int, level: float = 0.95
) -> tuple[float, float, float]:
    """Stationary-bootstrap CI for the ANNUALISED Sharpe.

    Politis & Romano (1994) bootstrap with the Politis & White (2004) block length.
    """
    block = float(optimal_block_length(excess)["stationary"].iloc[0])
    # arch accepts a float expected block length; its stubs say int
    bs = StationaryBootstrap(max(block, 1.0), excess, seed=np.random.default_rng(seed))  # type: ignore[arg-type]

    def f(x: np.ndarray) -> float:
        return float(x.mean() / x.std(ddof=1) * np.sqrt(PPY))

    draws = np.array([f(np.asarray(data[0][0])) for data in bs.bootstrap(reps)])
    a = (1 - level) / 2
    return float(np.quantile(draws, a)), float(np.quantile(draws, 1 - a)), block


def psr(sr: float, sr_star: float, t: int, skew: float, kurt: float) -> float:
    """Probabilistic Sharpe Ratio, per-period inputs. Variance evaluated under H0 (at sr_star) as in
    Lopez de Prado, Lipton & Zoonekynd (2025), refining Bailey & Lopez de Prado (2012)."""
    return float(stats.norm.cdf((sr - sr_star) / np.sqrt(sr_variance(sr_star, t, skew, kurt))))


def min_trl(sr: float, sr_star: float, skew: float, kurt: float, alpha: float = 0.05) -> float:
    """Minimum track record length (periods) for PSR(sr_star) >= 1 - alpha (2025 convention)."""
    if sr <= sr_star:
        return float("inf")
    z = stats.norm.ppf(1 - alpha)
    return float(sr_variance(sr_star, 1, skew, kurt) * (z / (sr - sr_star)) ** 2)


def expected_max_sharpe(var_trials: float, n_trials: float) -> float:
    """SR*_0: expected maximum per-period Sharpe among n independent zero-skill trials."""
    if n_trials <= 1:
        return 0.0
    a = (1 - EULER_GAMMA) * stats.norm.ppf(1 - 1 / n_trials)
    b = EULER_GAMMA * stats.norm.ppf(1 - 1 / (n_trials * np.e))
    return float(np.sqrt(var_trials) * (a + b))


def dsr(excess: np.ndarray, trial_srs: np.ndarray, n_trials: float) -> tuple[float, float]:
    """Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014). Returns (DSR, SR*_0 per period)."""
    sr, g3, g4 = _moments(excess)
    sr0 = expected_max_sharpe(float(np.var(trial_srs, ddof=1)), n_trials)
    return psr(sr, sr0, len(excess), g3, g4), sr0


def effective_n(trial_returns: pd.DataFrame) -> float:
    """Effective number of independent trials: participation ratio of the correlation eigenvalues.

    A simple substitute for the ONC clustering of Lopez de Prado & Lewis (2019); label [S].
    """
    ev = np.linalg.eigvalsh(np.corrcoef(trial_returns.to_numpy(), rowvar=False))
    ev = np.clip(ev, 0, None)
    return float(ev.sum() ** 2 / (ev**2).sum())


def lw_sharpe_diff(r1: np.ndarray, r2: np.ndarray) -> tuple[float, float, float]:
    """Ledoit & Wolf (2008) HAC test of equal Sharpe ratios on excess returns.

    Delta method with a Newey-West (Bartlett) long-run covariance instead of the paper's prewhitened
    QS kernel. Returns (annualised SR difference, its standard error, two-sided p-value).
    """
    t = len(r1)
    m1, m2 = r1.mean(), r2.mean()
    g1, g2 = (r1**2).mean(), (r2**2).mean()
    v1, v2 = g1 - m1**2, g2 - m2**2
    diff = m1 / np.sqrt(v1) - m2 / np.sqrt(v2)
    grad = np.array([g1 / v1**1.5, -g2 / v2**1.5, -0.5 * m1 / v1**1.5, 0.5 * m2 / v2**1.5])
    y = np.column_stack([r1 - m1, r2 - m2, r1**2 - g1, r2**2 - g2])
    lags = int(np.floor(4 * (t / 100) ** (2 / 9)))
    psi = y.T @ y / t
    for lag in range(1, lags + 1):
        g = y[lag:].T @ y[:-lag] / t
        psi += (1 - lag / (lags + 1)) * (g + g.T)
    se = float(np.sqrt(grad @ psi @ grad / t))
    p = float(2 * (1 - stats.norm.cdf(abs(diff) / se)))
    return float(diff * np.sqrt(PPY)), se * np.sqrt(PPY), p


def pbo_cscv(perf: pd.DataFrame, n_blocks: int = 16) -> tuple[float, np.ndarray]:
    """Probability of Backtest Overfitting via CSCV (Bailey, Borwein, Lopez de Prado & Zhu).

    perf: T x N matrix of per-period returns for N configurations. Selection metric: Sharpe.
    Returns (PBO, array of logits).
    """
    x = perf.to_numpy()
    t, n = x.shape
    size = t // n_blocks
    blocks = [x[i * size : (i + 1) * size] for i in range(n_blocks)]
    s1 = np.stack([b.sum(0) for b in blocks])
    s2 = np.stack([(b**2).sum(0) for b in blocks])
    m = size * n_blocks / 2

    def sr(sel: np.ndarray) -> np.ndarray:
        mu = s1[sel].sum(0) / m
        var = s2[sel].sum(0) / m - mu**2
        return np.asarray(mu / np.sqrt(var))

    logits = []
    for combo in combinations(range(n_blocks), n_blocks // 2):
        mask = np.zeros(n_blocks, bool)
        mask[list(combo)] = True

        is_sr, oos_sr = sr(mask), sr(~mask)
        best = int(np.argmax(is_sr))
        rank = stats.rankdata(oos_sr)[best]
        w = rank / (n + 1)
        logits.append(np.log(w / (1 - w)))
    lam = np.array(logits)
    return float(np.mean(lam <= 0)), lam


def spa_test(bench: np.ndarray, models: np.ndarray, reps: int, seed: int) -> dict[str, float]:
    """Hansen SPA: can any model beat the benchmark? Loss = negative return. Consistent p-value."""
    block = float(optimal_block_length(bench)["stationary"].iloc[0])
    spa = SPA(
        -bench,
        -models,
        block_size=max(round(block), 1),
        reps=reps,
        bootstrap="stationary",
        seed=np.random.default_rng(seed),
    )
    spa.compute()
    pv = spa.pvalues
    return {
        "lower": float(pv["lower"]),
        "consistent": float(pv["consistent"]),
        "upper": float(pv["upper"]),
    }


def haircut_sharpe(sr_annual: float, years: float, n_trials: int) -> float:
    """Harvey & Liu (2015) haircut Sharpe with a Bonferroni adjustment (secondary check)."""
    if sr_annual <= 0:
        return sr_annual
    t_stat = sr_annual * np.sqrt(years)
    p = 2 * (1 - stats.norm.cdf(t_stat))
    p_adj = min(1.0, p * n_trials)
    t_adj = stats.norm.ppf(1 - p_adj / 2)
    return float(max(t_adj, 0.0) / np.sqrt(years))
