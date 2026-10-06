"""M6 verification: BSM identities, Greeks vs finite differences, Derman-Kamal hedging error."""

import numpy as np
import pandas as pd
import pytest

from portopt.hedging.bsm import greeks, price
from portopt.hedging.options import Leg, gbm_hedge_error, option_strategy, third_fridays
from portopt.hedging.overlays import futures_beta_hedge, static_derisk

S, K, T, R, Q, V = 100.0, 95.0, 0.25, 0.04, 0.015, 0.2


def test_put_call_parity() -> None:
    c = float(price("call", S, K, T, R, Q, V))
    p = float(price("put", S, K, T, R, Q, V))
    assert c - p == pytest.approx(S * np.exp(-Q * T) - K * np.exp(-R * T), abs=1e-10)


def test_known_value_hull() -> None:
    # Hull, Options, Futures and Other Derivatives example:
    # S=42, K=40, r=10%, sigma=20%, T=0.5 -> c=4.76, p=0.81
    assert float(price("call", 42, 40, 0.5, 0.10, 0.0, 0.2)) == pytest.approx(4.76, abs=0.005)
    assert float(price("put", 42, 40, 0.5, 0.10, 0.0, 0.2)) == pytest.approx(0.81, abs=0.005)


@pytest.mark.parametrize("kind", ["call", "put"])
def test_greeks_match_finite_differences(kind: str) -> None:
    g = greeks(kind, S, K, T, R, Q, V)  # type: ignore[arg-type]
    h = 1e-3

    def p(s: float = S, t: float = T, v: float = V) -> float:
        return float(price(kind, s, K, t, R, Q, v))  # type: ignore[arg-type]

    assert float(g["delta"]) == pytest.approx((p(S + h) - p(S - h)) / (2 * h), abs=1e-5)
    assert float(g["gamma"]) == pytest.approx((p(S + h) - 2 * p() + p(S - h)) / h**2, abs=1e-4)
    assert float(g["vega"]) == pytest.approx((p(v=V + h) - p(v=V - h)) / (2 * h), abs=1e-4)
    assert float(g["theta"]) == pytest.approx(-(p(t=T + h) - p(t=T - h)) / (2 * h), abs=1e-3)


def test_discrete_hedge_error_scaling_and_derman_kamal() -> None:
    res = {n: gbm_hedge_error(100, 0.2, 0.0, 0.0, 1 / 12, n, 20_000, seed=1) for n in (21, 84)}
    # error shrinks like 1/sqrt(N): quadrupling rebalances halves the std
    assert res[21]["std_pnl"] / res[84]["std_pnl"] == pytest.approx(2.0, rel=0.1)
    for n, r in res.items():
        assert r["std_pnl"] == pytest.approx(r["derman_kamal"], rel=0.15), n
        assert abs(r["mean_pnl"]) < 3 * r["std_pnl"] / np.sqrt(20_000) + 1e-3


def test_third_fridays_and_strategy_without_options_is_index() -> None:
    sess = pd.bdate_range("2024-01-01", "2024-06-28")
    tf = third_fridays(sess)
    assert pd.Timestamp("2024-01-19") in tf and pd.Timestamp("2024-02-16") in tf
    rng = np.random.default_rng(0)
    close = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, len(sess))), index=sess)
    div = pd.Series(0.0, index=sess)
    rf = pd.Series(0.04, index=sess)
    vix = pd.Series(20.0, index=sess)
    # a put struck at ~0 is worthless: strategy must equal the index
    out = option_strategy(
        close, div, rf, vix, vix, [Leg("put", 1e-6, 1, 1, 1.0)], sess[0], sess[-1]
    )
    np.testing.assert_allclose(out.to_numpy(), (close.pct_change().iloc[1:]).to_numpy(), atol=1e-12)


def test_futures_hedge_removes_beta_and_static_derisk_matches_cagr() -> None:
    idx = pd.bdate_range("2015-01-01", periods=1500)
    rng = np.random.default_rng(1)
    mkt = pd.Series(rng.normal(0.0004, 0.01, len(idx)), index=idx)
    rf = pd.Series(0.0001, index=idx)
    port = 0.0001 + 0.7 * (mkt - rf) + rf + pd.Series(rng.normal(0, 0.003, len(idx)), index=idx)
    hedged, beta = futures_beta_hedge(port, mkt, rf, lam=0.97, roll_bps_per_quarter=0.0)
    seg = hedged.loc[idx[400] :]
    assert abs(np.cov(seg, mkt.loc[seg.index])[0, 1] / mkt.loc[seg.index].var()) < 0.05
    assert beta.iloc[-1] == pytest.approx(0.7, abs=0.08)

    def cagr(x: pd.Series) -> float:
        return float((1 + x).prod() ** (252 / len(x)) - 1)

    target = (cagr(port) + cagr(rf)) / 2  # strictly between cash and the portfolio
    mix, a = static_derisk(port, rf, target)
    assert cagr(mix) == pytest.approx(target, abs=1e-6)
    assert 0 < a < 1
