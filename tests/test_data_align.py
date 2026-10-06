import numpy as np
import pandas as pd
import pytest

from portopt.data.align import (
    crypto_snapshot,
    daily_rf,
    nyse_sessions,
    tbill_money_market_yield,
    total_return_from_actions,
)
from portopt.data.store import load_latest, save_raw, verify_manifest


def test_total_return_dividend_and_split() -> None:
    idx = pd.date_range("2024-01-01", periods=4, freq="D")
    close = pd.Series([100.0, 101.0, 50.0, 49.0], index=idx)
    actions = pd.DataFrame({"dividend": [0.5], "split_ratio": [1.0]}, index=[idx[1]])
    actions = pd.concat(
        [actions, pd.DataFrame({"dividend": [0.0], "split_ratio": [2.0]}, index=[idx[2]])]
    )
    r = total_return_from_actions(close, actions, apply_splits=True)
    assert r.iloc[0] == pytest.approx((101.0 + 0.5) / 100.0 - 1)
    assert r.iloc[1] == pytest.approx(2 * 50.0 / 101.0 - 1)
    assert r.iloc[2] == pytest.approx(49.0 / 50.0 - 1)
    r2 = total_return_from_actions(close, actions, apply_splits=False)
    assert r2.iloc[1] == pytest.approx(50.0 / 101.0 - 1)


def _hourly(start: str, end: str) -> pd.DataFrame:
    idx = pd.date_range(start, end, freq="h", tz="UTC")
    return pd.DataFrame({"close": np.arange(len(idx), dtype=float)}, index=idx)


def test_crypto_snapshot_uses_bucket_ending_at_close_dst_and_early_close() -> None:
    hourly = _hourly("2024-07-01", "2024-12-01")
    sess = nyse_sessions("2024-07-01", "2024-11-29")
    snap = crypto_snapshot(hourly, sess)
    # Summer (EDT): NYSE close 16:00 ET = 20:00 UTC -> bucket 19:00-20:00 UTC
    assert snap.loc["2024-07-01", "bucket_end_utc"] == pd.Timestamp("2024-07-01 20:00", tz="UTC")
    # Early close 2024-07-03 13:00 ET = 17:00 UTC
    assert snap.loc["2024-07-03", "bucket_end_utc"] == pd.Timestamp("2024-07-03 17:00", tz="UTC")
    # Winter (EST): 16:00 ET = 21:00 UTC
    assert snap.loc["2024-11-27", "bucket_end_utc"] == pd.Timestamp("2024-11-27 21:00", tz="UTC")
    # No lookahead anywhere
    assert (pd.DatetimeIndex(snap["bucket_end_utc"]) <= pd.DatetimeIndex(sess["close_utc"])).all()


def test_crypto_snapshot_marks_stale_prices_nan() -> None:
    hourly = _hourly("2024-07-01", "2024-07-02 10:00")  # nothing after 10:00 UTC on Jul 2
    sess = nyse_sessions("2024-07-01", "2024-07-02")
    snap = crypto_snapshot(hourly, sess)
    assert not np.isnan(snap.loc["2024-07-01", "price"])
    assert np.isnan(snap.loc["2024-07-02", "price"])


def test_daily_rf_accrues_weekend_into_monday() -> None:
    sess = pd.DatetimeIndex(nyse_sessions("2024-01-04", "2024-01-09").index)
    dtb3 = pd.Series(5.0, index=sess)
    rf = daily_rf(dtb3, sess)
    y = float(tbill_money_market_yield(pd.Series([5.0])).iloc[0])
    assert rf.loc["2024-01-05"] == pytest.approx(y / 360)  # Thu -> Fri
    assert rf.loc["2024-01-08"] == pytest.approx(3 * y / 360)  # Fri -> Mon
    assert np.isnan(rf.iloc[0])


def test_store_roundtrip_and_tamper_detection(tmp_path) -> None:  # type: ignore[no-untyped-def]
    df = pd.DataFrame({"x": [1.0, 2.0]})
    path = save_raw(df, "src", "SYM", {"licence": "test"}, data_dir=tmp_path)
    pd.testing.assert_frame_equal(load_latest("src", "SYM", data_dir=tmp_path), df)
    assert verify_manifest(tmp_path) == []
    pd.DataFrame({"x": [9.0]}).to_parquet(path)
    assert verify_manifest(tmp_path) != []
    with pytest.raises(ValueError, match="hash mismatch"):
        load_latest("src", "SYM", data_dir=tmp_path)
