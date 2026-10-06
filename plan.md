# Phase 2: Plan

Status: **awaiting approval**. No code is written until the owner says "implement".

Educational project only, not investment advice.

## 1. Objective and risk budget

**Objective:** maximize risk-adjusted return (net Sharpe ratio, with Sortino and Calmar as secondary measures) subject to an explicit risk budget. Compare against equal-weight (1/N) and 60/40 benchmarks.

The defaults below are recorded in `decisions.md` and can be changed before "implement".

| Item | Regime U: unlevered ("retail"), the **headline** | Regime R: risk-matched (comparison) |
|---|---|---|
| Volatility | Ex-ante vol **cap** 10%/yr. Any residual sits in cash earning the T-bill rate | Every strategy scaled to an ex-ante vol **target** of 8%/yr |
| Leverage | 1.0 (none) | Gross leverage cap 2.0. Borrowing at T-bill + 50 bp |
| Per-asset cap | 30% | 30% of the unlevered weights |
| Crypto group cap (add-on only) | 10% total, 5% per coin | same |
| Turnover cap | 50% one-way per rebalance | same |
| Costs | Linear, by asset group (see `docs/research/04_validation.md`), swept 0×/1×/2×/3× | same |
| Vol estimator for overlay | EWMA λ=0.97, with a 15% relative deadband on the scale factor | same |

Why two regimes: risk parity and min-variance run at about 4-6% vol, so an unlevered cap compares portfolios that carry different amounts of risk (red-team B3).

## 2. Universe

- **Core-14** ETFs (headline result): SPY, QQQ, IWM, EFA, EEM, VNQ, TLT, IEF, SHY, LQD, HYG, TIP, GLD, DBC.
- **Cash:** an explicit cash asset that earns the T-bill rate.
- **Crypto add-on:** BTC and ETH. They are evaluated as core-14 versus core-14 + crypto over a common window. The window starts once ETH has 252 sessions of clean history (exact date fixed in M1).

Disclosed biases: the ETF list is selection-biased toward survivors, and the crypto choice uses hindsight.

## 3. Data splits (NYSE sessions)

| Segment | Dates | Use |
|---|---|---|
| Data start | 2007-04-11 (HYG inception, the binding asset; verify in M1) | |
| Burn-in | first 252 sessions | Estimation windows only |
| Development | ~2008-04 to 2019-12 | Walk-forward plus a small hyperparameter grid. Includes the GFC and 2011 |
| Validation | 2020-01 to 2021-12 | One pass to confirm the chosen configurations (COVID) |
| Pseudo out-of-sample holdout | 2022-01 to latest available (≈2026-09) | Evaluated **once**. Includes the 2022 correlation flip and the April 2025 shock. Called "pseudo" because these regimes are public knowledge |

The holdout dates are written in `prereg.yaml`, committed before the first backtest, and the report cites that commit's hash.

## 4. Walk-forward protocol

- **Rebalance schedule:** monthly, on the last NYSE session of the month. Signal computed at close t, trades executed at close t+1.
- **Sensitivity checks:** quarterly rebalancing, and a ±20% relative drift band.
- **Estimation window:** 252-session rolling by default.
- **Grid** (each combination counts as a trial):
  - window: 504, 756, expanding
  - covariance: sample, EWMA, Ledoit-Wolf
- **Turnover** is measured against drifted weights. Costs are charged on that turnover.
- **Methods:** listed in `docs/research/02_methods.md` §5.
- **Benchmarks:** 1/N and 60/40 SPY/IEF.

## 5. Metrics

Definitions are in `docs/research/04_validation.md` §2.

**Per strategy:**
- **Return and risk:**
  - CAGR and volatility
  - Sharpe (with Lo standard error and bootstrap 95% CI), Sortino
  - Max drawdown (with bootstrap distribution), drawdown duration, Calmar
  - Historical VaR/CVaR at 95% and 99%, plus Cornish-Fisher VaR with a validity flag
- **Exposure:** beta to SPY, Euler risk contributions
- **Trading:** turnover, cost drag, hedge cost drag

**Inference:**
- Ledoit-Wolf Sharpe-difference test against 1/N and 60/40
- PSR and MinTRL
- DSR using the complete trial log
- PBO via CSCV
- Hansen SPA test

**Diagnostics:**
- Results by regime and stress window
- Rolling 36-month Sharpe and stock-bond correlation
- Weight and risk-contribution area charts
- Turnover vs net Sharpe frontier
- Cost break-even

## 6. Milestones (each must pass its check before the next starts)

| # | Milestone | Deliverable | Verification check |
|---|---|---|---|
| M0 | Scaffold | `pyproject.toml` (Python 3.12, uv lock), `src/portopt/` package, ruff, mypy (strict), pytest, GitHub Actions CI, `prereg.yaml` | `uv run pytest`, `ruff check` and `mypy` are clean in CI |
| M1 | Data layer | Fetchers: Tiingo, yfinance, Coinbase hourly, Coin Metrics, FRED (DTB3, DGS3MO, VIXCLS), Cboe CSVs (VIX, VIX3M, PPUT, CLL). Plus a raw immutable store, a SHA-256 manifest, our own CRSP-style adjustment, the XNYS alignment, the crypto 16:00 ET snapshot and a validation report | Cross-source tolerances in `01_data_audit.md` §3 pass. Our adjusted returns match Tiingo adjClose to ≤1 bp/day on 99% of days. Test: no crypto timestamp falls after the close of its assigned session. Manifest hashes re-verify |
| M2 | Risk models and optimizers | Covariance: sample, EWMA, Ledoit-Wolf (constant correlation and identity). Optimizers: 1/N, inverse-vol, min-var, ERC, HRP, max-Sharpe. Constraints from §1 | Oracle tests against skfolio/PyPortfolioOpt to 1e-4 on fixtures. ERC risk contributions equal to 1e-6. All constraints satisfied. Known answers on synthetic data |
| M3 | Backtest engine | Walk-forward loop, t+1 execution, drifted weights, costs, cash accrual, vol overlay, Regimes U and R | Hand-computed 3-asset golden case matches to 1e-10. No-lookahead test: perturbing data after t leaves weights at t unchanged. Zero-cost cross-check against `bt` on one strategy |
| M4 | Metrics and inference | `metrics.py` and `inference.py`, plus a JSONL trial log | Metrics match hand calculations on fixtures. PSR/DSR reproduce the reference examples (zoonek 2025 repo). PBO on pure-noise strategies ≥ 0.4, and on a planted-edge strategy ≤ 0.1 |
| M5 | Research runs | Development grid, then one validation pass, then one holdout pass, then the crypto add-on | The trial log is complete (count equals the configs run). The holdout was evaluated once (logged). The `prereg.yaml` hash is cited |
| M6 | Hedging overlay | (a) Modeled ES beta hedge, compared against SH. (b) BSM pricing and Greeks; delta-hedge simulator on GBM, then on historical SPY. (c) Protective put and collar, calibrated against PPUT and CLL. Static de-risk benchmark | Put-call parity holds to 1e-10. Greeks match finite differences to 1e-5. On GBM, hedge-error std is within MC error of Derman-Kamal. PPUT tracking error reported. Hedge cost drag and effectiveness table produced |
| M7 | Report | Static Plotly HTML report built from run artefacts only (local and private first; GitHub Pages after sign-off, D021) | Deterministic rebuild (same hash). Every number traces back to a run-log entry. It contains no raw vendor price series |
| M8 | Dashboard | Streamlit explorer over precomputed derived outputs (cost multiplier, vol target, λ, strategy selector) | App launches and a headless screenshot is captured. It reads only derived files |

Optional, flagged as scope expansion and done only if you approve:
- CVaR optimization, Schur Complementary (γ slider), HERC, nonlinear shrinkage, NCO
- Trend-following and CPPI overlays
- BTC futures hedge with a basis scenario
- CPCV/StepM teaching appendix
- Abdi-Ranaldo cost calibration

## 7. Repo layout (planned)

```
src/portopt/{data,risk,optimize,backtest,metrics,inference,hedging,report}/
tests/            # synthetic fixtures; no vendor data
configs/          # YAML experiment configs
prereg.yaml       # committed before the first backtest
data/             # gitignored (licensing)
runs/             # gitignored raw outputs; derived summaries are exported
app/              # Streamlit
docs/research/    # Phase 0-1 notes
```

## 8. Final report format

When the work is finished, every component is listed as done / verified / untested.
