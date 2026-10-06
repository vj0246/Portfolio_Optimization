# Phase 1a: Allocation Methods, Libraries, Constraints

Checked 2026-10-06. Labels: **[V]** citation/URL seen, **[L]** likely (not re-checked this session), **[S]** judgement.

## 1. Core finding that shapes every choice

DeMiguel, Garlappi & Uppal (2009, *RFS* 22(5):1915-1953) tested 14 optimized models on 7 datasets, and none consistently beat 1/N out of sample. They estimate sample mean-variance needs about 3,000 months of data to beat 1/N with 25 assets [V] (https://ideas.repec.org/a/oup/rfinst/v22y2009i5p1915-1953.html).

Kritzman, Page & Turkington (2010, *FAJ* 66(2)) push back: 1/N wins mainly because the tests used short-window expected-return estimates [V] (https://ideas.repec.org/a/taf/ufajxx/v66y2010i2p31-39.html).

**Implication:** errors in the expected-return estimate μ dominate. Favour methods that use only the covariance matrix Σ, shrink Σ, and always show 1/N [S].

## 2. Methods

### Equal weight (1/N)
- **Use:** benchmark, no data needed.
- **Main weakness:** across asset classes it ignores risk, so the highest-volatility assets dominate portfolio risk.

### Inverse volatility
- **Use:** cheap risk-aware baseline.
- **Main weakness:** ignores correlations. It is the diagonal-Σ special case of ERC and HRP [L].

### Minimum variance
- **Use:** needs Σ only.
- **Main weakness:** concentrates in low-volatility assets and is the most Σ-sensitive of the Σ-only methods. HRP sits between it and inverse-vol [V-secondary] (https://repository.essex.ac.uk/43923/).

### Max-Sharpe mean-variance
- **Primary source:** Markowitz (1952) *JF* [L]; Michaud (1989) *FAJ* 45(1), "estimation-error maximizers" [V].
- **Modern reference:** Boyd et al. (2024) *JPM* 50(8), "Markowitz Portfolio Construction at Seventy" [V] (https://arxiv.org/abs/2401.05080).
- **Main weakness:** corner solutions and high turnover.
- **Status:** cautionary example only.

### ERC risk parity
- **Primary source:** Maillard, Roncalli & Teiletche (2010) *JPM* 36(4) [V-bib].
- **Main weakness:** bond-heavy, so it needs leverage to reach an equity-like return. Its track record was flattered by the bond bull market [L].

### HRP
- **Primary source:** López de Prado (2016) *JPM* 42(4):59-69 [V] (https://papers.ssrn.com/abstract=2708678).
- **Main weakness:** the original evidence is Monte Carlo, and independent out-of-sample evidence is mixed and low quality [V]. Results depend on the linkage and distance choices.
- **Hype flag:** treat it as a heuristic.

### HERC
- **Primary source:** Raffinot (2018) SSRN 3237540 [V].
- **Main weakness:** HRP's issues plus the choice of cluster count.

### NCO
- **Primary source:** López de Prado (2019) SSRN 3469961 [V].
- **Main weakness:** evidence is mostly the author's own simulations [L].

### Schur Complementary
- **Primary source:** Cotton (2024) arXiv 2411.05807 [V]; follow-up arXiv 2606.14798 (2026) [V].
- **Main weakness:** not peer-reviewed.
- **Why it is interesting:** γ interpolates between HRP and min-var, which teaches the continuum well. Implemented in skfolio.

### Black-Litterman
- **Primary sources:** Black & Litterman (1992) *FAJ* 48(5) [V]; He & Litterman (1999) [V-sec]; Idzorek (2007) [V-sec].
- **Main weakness:** needs market-cap prior weights, which are ill-defined for gold and crypto, and needs views the project does not honestly have.

### CVaR optimization
- **Primary source:** Rockafellar & Uryasev (2000) *J. Risk* 2(3) [V].
- **Main weakness:** a 95% tail on 750 days is only about 37 observations, so results are noisy.

### Ledoit-Wolf shrinkage
- **Primary sources:** 2003 *JEF* (single-index target), 2004 *JPM* (constant-correlation target), 2017 *RFS* and 2020 *AoS* (nonlinear) [V].
- **Main weakness:** sklearn's `LedoitWolf` shrinks toward a scaled identity, not the *JPM* targets [L]. With N/T small, nonlinear shrinkage adds little.

### Volatility targeting
- **Primary sources:** Moreira & Muir (2017) *JF* [V]; Harvey et al. (2018) *JPM* 45(1) [V].
- **Main weakness:** the Sharpe-ratio gain is contested. Cederburg et al. (2020) *JFE* find no systematic real-time win [V]; DeMiguel et al. (2024) *JF* rebut it [V].
- **What holds up:** tail reduction is robust.

### Factor-based allocation
- **Primary source:** Boyd et al. (2024) [V].
- **Main weakness:** with 14-16 assets it helps risk attribution more than estimation.

### Distributionally robust optimization (DRO)
- **Primary sources:** Mohajerin Esfahani & Kuhn (2018) [V]; Blanchet et al. (2022) [V].
- **Main weakness:** in practice it is roughly equivalent to regularization.

**Excluded:** "CRISP" (arXiv 2604.23833, single-author and unreplicated [V]) and deep learning, RL or LLM allocators (not reproducible) [S].

## 3. Library landscape (PyPI, 2026-10-06 [V])

| Library | Latest | Licence | Role in this project |
|---|---|---|---|
| cvxpy | 1.9.3 | Apache-2.0 | **Dependency**: optimization modelling |
| skfolio | 1.4.11 | BSD-3 | **Test oracle** (HRP, ERC, Schur, LW). Fast API churn, so pin it |
| PyPortfolioOpt | 1.6.0 | MIT | Test oracle (MVO, HRP) |
| Riskfolio-Lib | 7.4.0 | BSD-3 | Not used. Overlaps with skfolio |
| cvxportfolio | 1.5.1 | **GPLv3** | Not used. Copyleft |
| vectorbt | 1.1.1 | Apache + Commons Clause | Not used. Not OSI-licensed and signal-oriented |
| bt | 1.3.0 | MIT | Optional engine cross-check |
| backtrader | 1.9.78.123 (2023) | GPLv3 | Excluded. Unmaintained |
| zipline-reloaded | 3.1.1 | Apache-2.0 | Excluded. Calendar clashes with crypto, and overkill |
| quantstats | 0.0.86 | Apache-2.0 | Optional tearsheet. Set rf and periods explicitly |
| arch | (pin at M0) | NCSA | **Dependency**: bootstrap and SPA |
| exchange_calendars | 4.13.2 | Apache-2.0 | **Dependency**: XNYS sessions |

**Build vs depend (decided):**
- Covariance estimators, HRP, ERC, the backtest engine and metrics are built in-house. They are small, and this is where the bugs and the teaching both live.
- cvxpy handles convex problems.
- Libraries serve as test oracles only.

Yin et al. (2026, arXiv 2603.20319) found five open-source engines agree at zero cost and diverge by up to 3.71 pp with costs, with 7 bugs found [V]. So hand-computed test cases are mandatory.

## 4. Constraints (convex, cvxpy) [L unless noted]

- **Long-only and budget:** `sum(w) == 1`, `w >= 0`.
- **Caps:** per-asset `w <= w_max`; crypto group `sum(w[crypto]) <= c_max`.
- **Gross leverage:** `norm1(w) <= L`, used only in the risk-matched regime.
- **Turnover:** `norm1(w - w_drift) <= tau`, where `w_drift` is the drifted pre-trade weight.
- **Linear costs:** `kappa @ abs(w - w_drift)` in the objective.
  - The 3/2-power impact model [V, cvxportfolio docs] needs AUM and average daily volume (ADV), so it is **dropped for MVP** (red-team m1). Costs are linear only, and the cost-multiplier sweep covers the uncertainty.
- **Max-Sharpe:** use the homogeneous transform. It breaks with costs or turnover terms, so in that case fall back to the utility form `mu@w - gamma*w'Σw - costs`.
- **ERC:** solve the log-barrier problem `min ½y'Σy - Σ b_i log y_i`, then normalize. With caps, use SLSQP and cross-check against skfolio `RiskBudgeting`.
- **CVaR:** the Rockafellar-Uryasev LP.

## 5. Shortlist

**MVP:**
1. 1/N (benchmark)
2. 60/40 SPY/IEF (benchmark)
3. Inverse volatility
4. Min-variance, sample vs Ledoit-Wolf
5. ERC
6. HRP
7. Max-Sharpe with caps, as the cautionary example

**Optional, in priority order** (each is a flagged scope expansion):
1. CVaR minimization
2. Schur Complementary (γ slider)
3. HERC
4. Nonlinear shrinkage
5. NCO

Black-Litterman is deprioritized because there are no honest views (red-team m8).
