"""M4 verification: reference values and planted-truth tests."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from portopt import inference as inf
from portopt import metrics as m

# Numeric example from Lopez de Prado, Lipton & Zoonekynd (2025), reference code functions.py
SR, G3, G4 = 0.036 / 0.079, -2.448, 10.164


def test_reference_values_2025_paper() -> None:
    assert round(np.sqrt(inf.sr_variance(SR, 24, G3, G4)), 3) == 0.329
    assert round(np.sqrt(inf.sr_variance(SR, 24, 0.0, 3.0)), 3) == 0.214
    assert round(inf.psr(SR, 0.0, 24, G3, G4), 3) == 0.987
    assert round(inf.psr(SR, 0.1, 24, G3, G4), 3) == 0.939
    assert round(inf.min_trl(SR, 0.0, G3, G4, alpha=0.05), 3) == 13.029


def test_expected_max_sharpe_matches_formula_and_simulation() -> None:
    n, var = 10, 0.1
    g = np.euler_gamma
    ref = np.sqrt(var) * (
        (1 - g) * stats.norm.ppf(1 - 1 / n) + g * stats.norm.ppf(1 - 1 / (n * np.e))
    )
    assert inf.expected_max_sharpe(var, n) == pytest.approx(ref, rel=1e-12)
    sims = np.random.default_rng(0).normal(0, np.sqrt(var), size=(200_000, n)).max(1).mean()
    assert inf.expected_max_sharpe(var, n) == pytest.approx(sims, rel=0.03)


def test_pbo_noise_high_planted_edge_low() -> None:
    # Under pure noise the IS winner's OOS rank is uniform, so E[PBO] = 0.5; average over seeds
    pbos = [
        inf.pbo_cscv(pd.DataFrame(np.random.default_rng(s).normal(0, 0.01, (2000, 20))), 16)[0]
        for s in range(8)
    ]
    assert 0.4 <= float(np.mean(pbos)) <= 0.6
    noise = pd.DataFrame(np.random.default_rng(1).normal(0, 0.01, size=(2000, 20)))
    edge = noise.copy()
    edge[0] += 0.002  # one genuinely better configuration
    pbo_edge, _ = inf.pbo_cscv(edge, 16)
    assert pbo_edge <= 0.1


def test_lw_sharpe_diff_size_and_power() -> None:
    rng = np.random.default_rng(2)
    # Size: under H0 (iid, equal Sharpe) the 5% test rejects about 5% of the time
    rej = [
        inf.lw_sharpe_diff(rng.normal(4e-4, 0.01, 1000), rng.normal(4e-4, 0.01, 1000))[2] < 0.05
        for _ in range(400)
    ]
    assert 0.02 <= float(np.mean(rej)) <= 0.09
    a = rng.normal(0.0004, 0.01, 3000)
    b = rng.normal(0.0004, 0.01, 3000)
    _, _, p_diff = inf.lw_sharpe_diff(a + 0.001, b)
    assert p_diff < 0.01
    d, se, _ = inf.lw_sharpe_diff(a, b)
    assert se > 0 and np.isfinite(d)


def test_bootstrap_ci_covers_point_estimate() -> None:
    x = np.random.default_rng(3).normal(0.0004, 0.01, 2000)
    lo, hi, block = inf.bootstrap_sharpe_ci(x, 500, seed=1)
    point = x.mean() / x.std(ddof=1) * np.sqrt(252)
    assert lo < point < hi and block >= 1


def test_spa_detects_superior_model() -> None:
    rng = np.random.default_rng(4)
    bench = rng.normal(0.0002, 0.01, 2000)
    models = np.column_stack([bench + rng.normal(0, 0.002, 2000) for _ in range(3)])
    models[:, 0] += 0.002
    assert inf.spa_test(bench, models, 500, seed=1)["consistent"] < 0.05
    assert inf.spa_test(bench, models[:, 1:] - 0.001, 500, seed=1)["consistent"] > 0.2


def test_haircut_and_effective_n() -> None:
    assert inf.haircut_sharpe(1.0, 10, 1) == pytest.approx(1.0, rel=1e-6)
    assert inf.haircut_sharpe(1.0, 10, 100) < 1.0
    x = np.random.default_rng(5).normal(size=(500, 1))
    same = pd.DataFrame(np.hstack([x, x, x]))
    assert inf.effective_n(same) == pytest.approx(1.0, rel=1e-6)
    indep = pd.DataFrame(np.random.default_rng(6).normal(size=(5000, 4)))
    assert inf.effective_n(indep) == pytest.approx(4.0, rel=0.05)


def test_metrics_hand_values() -> None:
    idx = pd.bdate_range("2020-01-01", periods=4)
    r = pd.Series([0.10, -0.20, 0.05, 0.0], index=idx)
    mdd, dur = m.max_drawdown(r)
    assert mdd == pytest.approx(1.1 * 0.8 / 1.1 - 1)  # peak 1.10, trough 0.88
    assert dur == 3
    rf = pd.Series(0.0, index=idx)
    ex = r.to_numpy()
    assert m.sortino(r, rf) == pytest.approx(
        ex.mean() / np.sqrt(np.mean(np.minimum(ex, 0) ** 2)) * np.sqrt(252)
    )
    v, c = m.var_cvar_hist(pd.Series(np.arange(-50, 50) / 1000), 0.95)
    assert v > 0 and c >= v
    _, ok = m.cornish_fisher_var(pd.Series(np.random.default_rng(0).normal(size=5000)), 0.95)
    assert ok
