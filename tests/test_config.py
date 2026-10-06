from portopt.config import load_prereg


def test_prereg_loads_and_is_consistent() -> None:
    p = load_prereg()
    assert len(p.universe.core) == 14
    assert p.splits.development_end < p.splits.validation_start <= p.splits.validation_end
    assert p.splits.validation_end < p.splits.holdout_start <= p.splits.holdout_end
    assert p.costs_bps_one_way.bps("SPY") == 2.0
    assert p.costs_bps_one_way.bps("EEM") == p.costs_bps_one_way.default
    assert p.risk_budget.crypto_per_asset_cap * len(p.universe.crypto) <= 0.10 + 1e-12
