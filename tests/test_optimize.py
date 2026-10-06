"""M2 verification: oracle tests vs scikit-learn / PyPortfolioOpt / skfolio on synthetic data."""

import numpy as np
import pandas as pd
import pytest
from pypfopt import EfficientFrontier, HRPOpt
from pypfopt.risk_models import CovarianceShrinkage
from sklearn.covariance import LedoitWolf

from portopt.optimize import (
    apply_caps,
    equal_weight,
    erc,
    hrp,
    inverse_vol,
    max_sharpe,
    min_variance,
)
from portopt.risk import (
    ewma_cov,
    ledoit_wolf_cc,
    ledoit_wolf_identity,
    risk_contributions,
    sample_cov,
)


@pytest.fixture(scope="module")
def rets() -> np.ndarray:
    rng = np.random.default_rng(7)
    n = 8
    a = rng.normal(size=(n, n))
    vols = np.linspace(0.005, 0.03, n)
    m = a @ a.T + n * np.eye(n)
    corr = m / np.sqrt(np.outer(np.diag(m), np.diag(m)))
    cov = corr * np.outer(vols, vols)
    mu = np.linspace(0.0001, 0.0006, n)
    return rng.multivariate_normal(mu, cov, size=750)


def test_ledoit_wolf_identity_matches_sklearn(rets: np.ndarray) -> None:
    ours, delta = ledoit_wolf_identity(rets)
    sk = LedoitWolf().fit(rets)
    assert delta == pytest.approx(sk.shrinkage_, rel=1e-8)
    np.testing.assert_allclose(ours, sk.covariance_, rtol=1e-8)


def test_ledoit_wolf_cc_matches_definition_and_pypfopt(rets: np.ndarray) -> None:
    x = rets[:300]
    t, n = x.shape
    xc = x - x.mean(0)
    s = xc.T @ xc / t
    sd = np.sqrt(np.diag(s))
    r_bar = ((s / np.outer(sd, sd)).sum() - n) / (n * (n - 1))
    f = r_bar * np.outer(sd, sd)
    np.fill_diagonal(f, np.diag(s))
    pi = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            pi[i, j] = np.mean((xc[:, i] * xc[:, j] - s[i, j]) ** 2)
    rho = np.trace(pi)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            th_ii = np.mean((xc[:, i] ** 2 - s[i, i]) * (xc[:, i] * xc[:, j] - s[i, j]))
            th_jj = np.mean((xc[:, j] ** 2 - s[j, j]) * (xc[:, i] * xc[:, j] - s[i, j]))
            rho += (
                r_bar
                / 2
                * (np.sqrt(s[j, j] / s[i, i]) * th_ii + np.sqrt(s[i, i] / s[j, j]) * th_jj)
            )
    gamma = np.sum((f - s) ** 2)
    delta_def = max(0.0, min(1.0, (pi.sum() - rho) / gamma / t))
    cov, delta = ledoit_wolf_cc(x)
    assert delta == pytest.approx(delta_def, rel=1e-10)
    np.testing.assert_allclose(cov, delta * f + (1 - delta) * s, rtol=1e-12)
    # PyPortfolioOpt mixes ddof=1 and 1/T, so agreement is only to O(1/T)
    pp = CovarianceShrinkage(pd.DataFrame(x), returns_data=True, frequency=1)
    pp_cov = pp.ledoit_wolf(shrinkage_target="constant_correlation")
    assert delta == pytest.approx(pp.delta, rel=0.05)
    np.testing.assert_allclose(cov, pp_cov.to_numpy(), rtol=0.02)


def test_ewma_weights_recent_more(rets: np.ndarray) -> None:
    x = rets[:100].copy()
    x[-1] *= 10
    assert np.trace(ewma_cov(x, 0.9)) > np.trace(ewma_cov(x, 0.99))


def test_min_variance_matches_pypfopt(rets: np.ndarray) -> None:
    cov = sample_cov(rets)
    caps = np.full(8, 0.30)
    ours = min_variance(cov, caps)
    ef = EfficientFrontier(None, pd.DataFrame(cov), weight_bounds=(0, 0.30))
    ref = np.array(list(ef.min_volatility().values()))
    np.testing.assert_allclose(ours, ref, atol=1e-4)
    assert ours.max() <= 0.30 + 1e-6 and ours.sum() == pytest.approx(1.0)


def test_max_sharpe_matches_pypfopt(rets: np.ndarray) -> None:
    cov = sample_cov(rets)
    mu = rets.mean(0)
    caps = np.full(8, 0.30)
    ours = max_sharpe(mu, cov, caps)
    assert ours is not None
    ef = EfficientFrontier(pd.Series(mu), pd.DataFrame(cov), weight_bounds=(0, 0.30))
    ref = np.array(list(ef.max_sharpe(risk_free_rate=0.0).values()))
    sr = lambda w: (w @ mu) / np.sqrt(w @ cov @ w)  # noqa: E731
    assert sr(ours) >= sr(ref) - 1e-6
    np.testing.assert_allclose(ours, ref, atol=1e-3)
    assert ours.max() <= 0.30 + 1e-6
    assert max_sharpe(-np.abs(mu), cov, caps) is None
    # one positive asset but caps force holding losers: no positive capped portfolio
    mu2 = np.full(8, -1e-3)
    mu2[0] = 1e-3
    assert max_sharpe(mu2, cov, caps) is None


def test_erc_equalises_risk_contributions(rets: np.ndarray) -> None:
    cov = sample_cov(rets)
    w = erc(cov)
    rc = risk_contributions(w, cov)
    np.testing.assert_allclose(rc / rc.sum(), np.full(8, 1 / 8), atol=1e-8)
    b = np.arange(1, 9, dtype=float)
    w2 = erc(cov, b)
    rc2 = risk_contributions(w2, cov)
    np.testing.assert_allclose(rc2 / rc2.sum(), b / b.sum(), atol=1e-8)


def test_erc_matches_skfolio(rets: np.ndarray) -> None:
    from skfolio.measures import RiskMeasure
    from skfolio.moments import EmpiricalCovariance
    from skfolio.optimization import RiskBudgeting
    from skfolio.prior import EmpiricalPrior

    model = RiskBudgeting(
        risk_measure=RiskMeasure.VARIANCE,
        prior_estimator=EmpiricalPrior(covariance_estimator=EmpiricalCovariance()),
    ).fit(rets)
    cov = np.cov(rets, rowvar=False, ddof=1)
    np.testing.assert_allclose(erc(cov), model.weights_, atol=1e-4)


def test_hrp_matches_pypfopt(rets: np.ndarray, monkeypatch: pytest.MonkeyPatch) -> None:
    import scipy.cluster.hierarchy as sch

    # PyPortfolioOpt 1.6.0 reads a private scipy attribute removed in scipy 1.18
    monkeypatch.setattr(sch, "_LINKAGE_METHODS", {"single": 0}, raising=False)
    cov = sample_cov(rets)
    ours = hrp(cov)
    cols = [f"a{i}" for i in range(8)]
    ref = HRPOpt(cov_matrix=pd.DataFrame(cov, index=cols, columns=cols)).optimize(
        linkage_method="single"
    )
    np.testing.assert_allclose(ours, np.array([ref[c] for c in cols]), atol=1e-10)


def test_inverse_vol_and_equal_weight() -> None:
    cov = np.diag([0.01, 0.04])
    np.testing.assert_allclose(inverse_vol(cov), [2 / 3, 1 / 3])
    np.testing.assert_allclose(equal_weight(4), 0.25)


def test_apply_caps_redistributes_pro_rata() -> None:
    out = apply_caps(np.array([0.5, 0.3, 0.2]), np.full(3, 0.45))
    np.testing.assert_allclose(out, [0.45, 0.33, 0.22])  # excess shared pro rata
    out2 = apply_caps(np.array([0.6, 0.3, 0.1]), np.full(3, 0.4))
    np.testing.assert_allclose(out2, [0.4, 0.4, 0.2])  # cascades over iterations
    with pytest.raises(ValueError):
        apply_caps(out, np.full(3, 0.3))
