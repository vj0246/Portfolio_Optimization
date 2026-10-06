# Phase 1c: Backtest Validation Protocol

Checked 2026-10-06. Labels: **[V]** source seen, **[L]** likely, **[S]** judgement.

## 1. Pitfalls and mitigations

### Estimation error
**Mitigation:** prefer Σ-only methods, shrink Σ, and always show 1/N (DeMiguel et al. 2009 [V]). Report weight stability.

### Overfitting and data snooping
**Mitigations:**
- A pre-registration file commits the strategies, grids, metrics and splits before the first backtest.
- A complete trial log records every run.
- DSR is computed with the logged trial count.
- PBO is computed via CSCV.
- Supporting sources: the False Strategy Theorem (López de Prado & Bailey, *AMM* 2021 [V]) and Arnott, Harvey & Markowitz (2019) [V].

### Lookahead
**Mitigations:**
- Compute the signal at close t and execute at close t+1.
- Never fit scalers or shrinkage targets on the full sample.
- A unit test enforces both.

### Survivorship and selection
**Mitigations:**
- The universe is ETF-only, chosen ex ante, and disclosed.
- BTC and ETH were chosen with hindsight, so they are an add-on experiment and not part of the headline (red-team B2).

### Regime change
**Mitigations:**
- Results are segmented by regime: 2008 GFC, 2011, Mar 2020, 2022 stock-bond correlation flip [V], Apr 2025.
- Report rolling 36-month Sharpe and stock-bond correlation.

### Crypto data quality
**Mitigations:**
- Use the 16:00 ET hourly snapshot (see `01_data_audit.md`).
- Never use free-feed volume.
- Cross-check against Coin Metrics, and against the spot ETFs from 2024.

### Mixed calendars
**Mitigations:**
- Use NYSE sessions only, with weekend crypto returns folded into the next session.
- Never forward-fill equities.
- Annualize with √252 everywhere; never mix in √365.
- The risk model scales the Monday crypto return by elapsed time.

### Engine bugs
**Mitigation:** hand-computed golden tests. Engines are known to diverge once costs are nonzero (Yin et al. 2026 [V]).

### Pseudo out-of-sample
Everyone already knows how 2022-2026 went, so the holdout is labeled "pseudo-OOS" [S].

## 2. Metrics: standard definitions

- **Sharpe:**
  - Formula: mean(r − rf) / std(r − rf) on daily returns, × √252.
  - rf: DTB3 converted from discount basis to a daily rate.
  - Standard error: Lo (2002) [V] / Opdyke (2007) [V].
  - Confidence interval: stationary bootstrap (Politis & Romano 1994; Politis-White block length) [V, `arch`].
- **Sortino:**
  - Downside deviation versus target 0, averaged over **all** periods.
- **Max drawdown, drawdown duration, Calmar:**
  - Calmar = CAGR / |MDD| over the full sample.
  - Max drawdown is reported with a bootstrap distribution.
- **VaR / CVaR at 95% and 99%:**
  - Historical primary; parametric for comparison.
  - Cornish-Fisher with a validity-domain flag, since it is unreliable at crypto-like kurtosis (Maillard 2012 [V]).
- **Beta:**
  - Against SPY, on aligned sessions only.
- **Euler risk contribution:**
  - RC_i = w_i(Σw)_i / σ_p, which sums to σ_p.
  - Uses the same Σ estimator as the optimizer.
- **Turnover:**
  - One-way: ½Σ|w_target − w_drifted|, measured against **drifted** weights, not the previous target.
- **Cost drag and hedge cost drag:**
  - Gross minus net annualized return.
  - The hedge component is reported separately.

## 3. Statistical inference (minimal credible set, per red-team M3)

**Report:**
1. A 95% stationary-bootstrap CI for every Sharpe ratio.
2. The Ledoit-Wolf (2008) robust Sharpe-difference test against 1/N and against 60/40 [V].
3. PSR (Bailey & López de Prado 2012) and MinTRL [V].
4. DSR (Bailey & López de Prado 2014) [V], using the complete trial log and the effective N (López de Prado & Lewis 2019) [V].
5. PBO via CSCV, S=16 (Bailey, Borwein, López de Prado & Zhu) [V]. Target below 0.3.
6. Hansen SPA against 1/N (`arch`) [V].
7. Harvey-Liu haircut Sharpe as a secondary check [V].

**Appendix / teaching only:**
- CPCV and StepM, demonstrated on the synthetic dataset where the truth is known.
- Rationale: allocators with 2-4 hyperparameters and causal estimation do not need CPCV for headline numbers.

**Reference:** López de Prado, Lipton & Zoonekynd (2025), "How to Use the Sharpe Ratio" [V] (https://papers.ssrn.com/abstract=5520741), with code at github.com/zoonek/2025-sharpe-ratio [V].

**Honesty note:**
- A holdout of about 4.75 years gives a Sharpe standard error of roughly 0.45, so most pairwise tests will not reject [S, arithmetic: SE≈√(1/T_years)].
- Present this as the result, not a failure.

## 4. Transaction costs

Base one-way costs [L, to be calibrated]:

| Asset group | One-way cost |
|---|---|
| Mega-liquid ETFs (SPY, QQQ, IEF, SHY, GLD, TLT) | 2 bp |
| Other ETFs (IWM, EFA, EEM, VNQ, LQD, HYG, TIP, DBC) | 5-10 bp |
| BTC/ETH | 25 bp |

The BTC/ETH figure assumes advanced/maker fee tiers; retail Coinbase fees are much higher (red-team M6).

**Optional calibration:** Abdi-Ranaldo (2017) [V] and Corwin-Schultz (2012) [V] spread estimates from daily high/low/close, floored at a minimum.

**Sensitivity:**
- Multipliers 0×, 1×, 2×, 3×.
- Report the break-even cost at which excess Sharpe over 1/N reaches 0.

## 5. Stress tests

**Historical windows:**
- 2008-09..2009-03
- 2011-07..2011-10
- 2020-02..2020-04
- 2022 (full year)
- 2025-04

**Synthetic shocks:**
- Equities −20% with bonds +5%, then the same equity shock with bonds −10%
- Gold ±15%
- Crypto −50%

**Correlation stress:**
- Replace Σ with an estimate from a crisis window, or push all correlations toward +0.8 (projected to PSD).
- Report the change in drawdown and in risk contributions.

## 6. Reproducibility

- Python 3.12 with a `uv.lock` lockfile.
- Seeded `numpy.random.default_rng`, with the seed passed to every bootstrap.
- Data manifest with SHA-256 hashes.
- YAML config validated by pydantic.
- JSONL run log: config hash, git SHA, data hash, metrics. This log **is** the DSR trial count.
- The pre-registration file's git hash is cited in the report.
