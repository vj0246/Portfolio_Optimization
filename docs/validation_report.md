# Data Validation Report

Generated 2026-10-06 15:35 UTC by `python -m portopt.cli validate`. Derived statistics only; no vendor price series. Window: 2007-04-11 to 2026-09-30.

**70/73 checks passed.**

| Check | Result | Detail |
|---|---|---|
| manifest hashes | PASS | 0 mismatched files |
| SPY session alignment | PASS | missing=0, extra=0 |
| SPY own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.14bp, max=2.5bp on 2020-03-20 00:00:00 |
| SPY price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| SPY outliers (|r|>15% or >8 sigma), review | PASS | none |
| QQQ session alignment | PASS | missing=0, extra=0 |
| QQQ own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.06bp, max=0.7bp on 2018-12-24 00:00:00 |
| QQQ price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| QQQ outliers (|r|>15% or >8 sigma), review | PASS | none |
| IWM session alignment | PASS | missing=0, extra=0 |
| IWM own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.19bp, max=1.3bp on 2009-03-24 00:00:00 |
| IWM price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| IWM outliers (|r|>15% or >8 sigma), review | PASS | none |
| EFA session alignment | PASS | missing=0, extra=0 |
| EFA own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.01bp, max=6.0bp on 2012-06-21 00:00:00 |
| EFA price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| EFA outliers (|r|>15% or >8 sigma), review | PASS | 2008-10-13 +15.89% |
| EEM session alignment | PASS | missing=0, extra=0 |
| EEM own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.01bp, max=4.3bp on 2012-06-21 00:00:00 |
| EEM price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| EEM outliers (|r|>15% or >8 sigma), review | PASS | 2008-10-13 +22.77%; 2008-10-15 -16.17%; 2008-10-28 +20.93% |
| VNQ session alignment | PASS | missing=0, extra=0 |
| VNQ own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.59bp, max=3.6bp on 2009-09-24 00:00:00 |
| VNQ price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| VNQ outliers (|r|>15% or >8 sigma), review | PASS | 2008-10-28 +15.64%; 2008-11-24 +17.01%; 2008-12-01 -19.51%; 2009-03-23 +16.17%; 2020-03-16 -17.73% |
| TLT session alignment | PASS | missing=0, extra=0 |
| TLT own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.33bp, max=1.3bp on 2008-12-01 00:00:00 |
| TLT price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| TLT outliers (|r|>15% or >8 sigma), review | PASS | none |
| TLT distributions per full year in [11,13] | PASS | min=11, max=12 |
| IEF session alignment | PASS | missing=0, extra=0 |
| IEF own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.13bp, max=0.5bp on 2009-06-01 00:00:00 |
| IEF price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| IEF outliers (|r|>15% or >8 sigma), review | PASS | none |
| SHY session alignment | PASS | missing=0, extra=0 |
| SHY own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.02bp, max=0.2bp on 2025-08-01 00:00:00 |
| SHY price sanity | PASS | non-positive=0, repeated-close runs>=3d=11 |
| SHY outliers (|r|>15% or >8 sigma), review | PASS | none |
| LQD session alignment | PASS | missing=0, extra=0 |
| LQD own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.18bp, max=0.8bp on 2008-12-01 00:00:00 |
| LQD price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| LQD outliers (|r|>15% or >8 sigma), review | PASS | 2008-09-16 -6.35% |
| HYG session alignment | PASS | missing=0, extra=0 |
| HYG own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4899, q99%=0.29bp, max=3.7bp on 2008-10-01 00:00:00 |
| HYG price sanity | PASS | non-positive=0, repeated-close runs>=3d=1 |
| HYG outliers (|r|>15% or >8 sigma), review | PASS | 2008-09-15 -3.67%; 2008-09-17 -6.01%; 2020-03-09 -4.30% |
| TIP session alignment | PASS | missing=0, extra=0 |
| TIP own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.13bp, max=1.1bp on 2022-05-02 00:00:00 |
| TIP price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| TIP outliers (|r|>15% or >8 sigma), review | PASS | none |
| GLD session alignment | PASS | missing=0, extra=0 |
| GLD own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.00bp, max=0.0bp on 2007-04-11 00:00:00 |
| GLD price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| GLD outliers (|r|>15% or >8 sigma), review | PASS | 2013-04-15 -8.78% |
| DBC session alignment | PASS | missing=0, extra=0 |
| DBC own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.00bp, max=4.4bp on 2008-12-15 00:00:00 |
| DBC price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| DBC outliers (|r|>15% or >8 sigma), review | PASS | none |
| SH session alignment | PASS | missing=0, extra=0 |
| SH own TR vs Yahoo adjclose (<=1bp, 99%) | PASS | n=4900, q99%=0.01bp, max=16.1bp on 2008-12-23 00:00:00 |
| SH price sanity | PASS | non-positive=0, repeated-close runs>=3d=0 |
| SH outliers (|r|>15% or >8 sigma), review | PASS | none |
| ETF cross-vendor check (Tiingo) | FAIL | PENDING: TIINGO_API_KEY not set (D022) |
| DTB3 (BEY) vs DGS3MO within 15bp on 95% of days | PASS | n=4872, median=0.2bp, q95=8.6bp |
| Cboe VIX vs FRED VIXCLS within 0.01 on 99% | PASS | n=4933, q99=0.000, max=0.00 |
| BTC snapshot: no bucket ends after session close | PASS | violations=0 |
| BTC snapshot staleness (>6h) after first price | PASS | stale sessions=0, median stale=0.00h, first=2015-07-21 |
| BTC Coinbase vs Coin Metrics daily returns (<=1%, 99%) | FAIL | best CM lag=1d: n=4087, q99%=178.95bp, max=451.4bp on 2017-05-08 00:00:00 |
| BTC 16:00 ET snapshot vs IBIT same-day corr > 0.95 and > lagged | PASS | n=680, same-day=1.000, snapshot lagged 1d=-0.078 |
| ETH snapshot: no bucket ends after session close | PASS | violations=0 |
| ETH snapshot staleness (>6h) after first price | PASS | stale sessions=0, median stale=0.00h, first=2016-05-18 |
| ETH Coinbase vs Coin Metrics daily returns (<=1%, 99%) | FAIL | best CM lag=1d: n=3781, q99%=234.14bp, max=2152.3bp on 2017-05-09 00:00:00 |
| ETH 16:00 ET snapshot vs ETHA same-day corr > 0.95 and > lagged | PASS | n=548, same-day=1.000, snapshot lagged 1d=-0.054 |
