"""M3 verification: golden hand-computed case and no-lookahead tests."""

import numpy as np
import pandas as pd
import pytest

from portopt.backtest import (
    MIN_HISTORY,
    SimConfig,
    StrategySpec,
    compute_targets,
    signal_dates,
    simulate,
)


def _panel(n_days: int = 320, n_assets: int = 3, seed: int = 0) -> tuple[pd.DataFrame, pd.Series]:
    idx = pd.bdate_range("2020-01-01", periods=n_days)
    rng = np.random.default_rng(seed)
    r = pd.DataFrame(
        rng.normal(0.0003, 0.01, size=(n_days, n_assets)),
        index=idx,
        columns=["A", "B", "C"][:n_assets],
    )
    rf = pd.Series(0.0001, index=idx)
    return r, rf


def test_signal_dates_are_month_ends_after_burn_in() -> None:
    r, _ = _panel()
    d = signal_dates(pd.DatetimeIndex(r.index), "monthly", r.index[MIN_HISTORY - 1])
    assert all(d >= r.index[MIN_HISTORY - 1])
    idx = pd.DatetimeIndex(r.index)
    for x in d:
        same_month = idx[(idx.year == x.year) & (idx.month == x.month)]
        assert x == same_month.max()
    assert d[-1] < r.index[-1]


def test_golden_equal_weight_with_costs() -> None:
    """Hand computation of the first two days around the first execution."""
    r, rf = _panel()
    caps = np.ones(3)
    tg = compute_targets(StrategySpec("equal_weight"), r.sub(rf, axis=0), caps)
    cfg = SimConfig(regime="none", cost_multiplier=1.0, turnover_cap=1.0)
    res = simulate(tg, r, rf, np.full(3, 10.0), cfg)
    sig = tg.weights.index[0]
    t0 = r.index[r.index.get_loc(sig) + 1]
    # Day t0: start all cash -> earns rf, then buy 1/3 each: cost = 10bp * 1.0 notional
    assert res.net.index[0] == t0
    assert res.gross.iloc[0] == pytest.approx(rf.loc[t0])
    assert res.net.iloc[0] == pytest.approx((1 + rf.loc[t0]) * (1 - 0.001) - 1, abs=1e-14)
    # Day t0+1: equal weights earn the average return; no trade
    t1 = res.net.index[1]
    assert res.net.iloc[1] == pytest.approx(r.loc[t1].mean(), abs=1e-14)
    # Drift: weights after t1 are proportional to (1 + r_i)
    t2 = res.net.index[2]
    w = (1 + r.loc[t1]) / 3 / (1 + r.loc[t1].mean())
    assert res.net.iloc[2] == pytest.approx(float(w @ r.loc[t2]), abs=1e-14)


def test_turnover_is_measured_against_drifted_weights() -> None:
    r, rf = _panel(400)
    tg = compute_targets(StrategySpec("equal_weight"), r.sub(rf, axis=0), np.ones(3))
    res = simulate(tg, r, rf, np.zeros(3), SimConfig(regime="none", turnover_cap=1.0))
    assert res.turnover.iloc[1] > 0  # equal-weight still trades because weights drifted
    assert res.turnover.iloc[1] < 0.1


@pytest.mark.parametrize("method", ["min_variance", "max_sharpe", "hrp", "erc"])
def test_no_lookahead(method: str) -> None:
    r, rf = _panel(420)
    caps = np.full(3, 0.6)
    spec = StrategySpec(method, 252, "ledoit_wolf_cc")  # type: ignore[arg-type]
    ex = r.sub(rf, axis=0)
    base = compute_targets(spec, ex, caps)
    cut = base.weights.index[1]
    r2 = r.copy()
    r2.loc[r2.index > cut] *= -3.0  # scramble the future
    pert = compute_targets(spec, r2.sub(rf, axis=0), caps)
    pd.testing.assert_frame_equal(base.weights.loc[:cut], pert.weights.loc[:cut])
    cfg = SimConfig(regime="U")
    a = simulate(base, r, rf, np.full(3, 5.0), cfg)
    b = simulate(pert, r2, rf, np.full(3, 5.0), cfg)
    pd.testing.assert_series_equal(a.net.loc[:cut], b.net.loc[:cut])


def test_regime_r_scales_to_target_and_borrows() -> None:
    r, rf = _panel(600)
    r = r * 0.3  # low-vol assets (~4.7% vol) so the 8% target needs leverage
    tg = compute_targets(StrategySpec("equal_weight"), r.sub(rf, axis=0), np.ones(3))
    res = simulate(
        tg,
        r,
        rf,
        np.zeros(3),
        SimConfig(regime="R", vol_level=0.08, leverage_cap=2.0, borrow_spread_bps=50),
    )
    assert (res.scale > 1.0).all() and (res.scale <= 2.0).all()
    assert (res.weights["CASH"] < 0).all()
    capped = simulate(tg, r, rf, np.zeros(3), SimConfig(regime="U", vol_level=0.10))
    assert (capped.scale <= 1.0).all()


def test_zero_cost_equal_weight_matches_bt() -> None:
    """Independent engine cross-check (Yin et al. 2026 found engines diverge mostly with costs)."""
    import bt

    r, rf = _panel(500)
    rf = rf * 0.0  # bt does not accrue interest on cash
    tg = compute_targets(StrategySpec("equal_weight"), r, np.ones(3))
    ours = simulate(tg, r, rf, np.zeros(3), SimConfig(regime="none", turnover_cap=1.0))
    prices = 100 * (1 + r).cumprod()
    exec_dates = list(ours.weights.index)
    strat = bt.Strategy(
        "ew",
        [
            bt.algos.RunOnDate(*exec_dates),
            bt.algos.SelectAll(),
            bt.algos.WeighEqually(),
            bt.algos.Rebalance(),
        ],
    )
    res = bt.run(bt.Backtest(strat, prices, integer_positions=False, progress_bar=False))
    bt_ret = res.prices["ew"].pct_change().loc[ours.net.index[1] :]
    np.testing.assert_allclose(ours.net.loc[bt_ret.index].to_numpy(), bt_ret.to_numpy(), atol=1e-10)
