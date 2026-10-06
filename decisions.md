# Decisions Log

Each entry records the decision, the rationale, the alternatives rejected, and its status.

**Status values:**
- `proposed`: awaiting owner approval
- `accepted`: confirmed by the owner
- `superseded`: replaced by a later decision

Research sources are in `docs/research/`. The adversarial review that changed several of these is summarized in `docs/research/05_red_team.md`.

---

## D001 Scope gate: no code before "implement"
- **Decision:** Phases 0-2 produce documents only.
- **Rationale:** the owner's explicit rule.
- **Consequence:** the cross-source data validation (Phase 0, step 3) needs code, so it moves to milestone M1.
- **Status:** accepted (owner rule).

## D002 Market and frequency
- **Decision:**
  - US market, USD base, daily frequency.
  - NYSE (XNYS) sessions are the master calendar.
- **Alternative rejected:** a 365-day calendar, because it would require forward-filling equity prices.
- **Status:** accepted (owner default).

## D003 Universe: core-14 ETFs headline, crypto as an add-on
- **Decision:**
  - Headline universe: SPY, QQQ, IWM, EFA, EEM, VNQ, TLT, IEF, SHY, LQD, HYG, TIP, GLD, DBC, plus cash.
  - BTC and ETH are evaluated as a paired add-on (core vs core+crypto) over a common window.
- **Rationale:**
  - No free survivorship-free single-stock data exists, and ETFs sidestep delisting bias.
  - Choosing BTC and ETH in 2026 is hindsight selection.
  - A universe that changes mid-sample confuses strategy skill with universe change.
- **Alternatives rejected:**
  - Single stocks (survivorship bias)
  - A varying universe as the headline (kept as a sensitivity check only)
  - A fixed 2016+ window for everything (loses the 2008 crisis)
- **Status:** accepted (owner, 2026-10-06, Q1).

## D004 Sample start 2007-04-11, GFC inside development
- **Decision:**
  - Data starts 2007-04-11, set by HYG's inception date (verify in M1).
  - Burn-in is 252 sessions.
  - Development runs to 2019, validation covers 2020-21, and the holdout runs from 2022 to the latest available date.
- **Rationale:**
  - 2008 is the best stress episode.
  - A longer holdout (~4.75 years) gives more statistical power than 2.75 years.
- **Alternative rejected:** a 2010 start with a 3-year burn-in, which loses the GFC and wastes data.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D005 Holdout is pre-registered and pseudo out-of-sample
- **Decision:**
  - `prereg.yaml` lists strategies, grids, metrics and splits, and is committed before the first backtest.
  - The holdout is evaluated once.
  - The report labels it "pseudo out-of-sample".
- **Rationale:** the 2022-26 regimes are public knowledge, so locking the code protects against code changes but not against the researcher's priors.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D006 Data sources

| Asset | Primary | Cross-check |
|---|---|---|
| ETFs | Tiingo (raw prices + `divCash` + `splitFactor`) | yfinance, local only |
| Crypto | Coinbase Exchange hourly candles | Coin Metrics Community |
| Risk-free rate | FRED DTB3, converted from discount basis | DGS3MO |
| Volatility indices | Cboe VIX/VIX3M CSV | FRED VIXCLS |
| Option strategy benchmarks | Cboe PPUT / CLL | n/a |
| Gold | GLD as proxy | n/a |

- **Rejected sources and why:**
  - Stooq: API key behind a CAPTCHA since 2026.
  - Alpha Vantage: free tier too small.
  - CoinGecko: free tier has only 365 days of history.
  - CryptoCompare: free tier retired.
  - Binance: blocked from the US, and prices are in USDT.
  - LBMA: licensed.
  - Massive: free tier has only 2 years of history.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D007 Raw data is stored, adjustments are self-computed, vendor data is never committed
- **Decision:**
  - Raw downloads go to immutable Parquet files, with a manifest recording SHA-256 and provenance.
  - Our own CRSP-style adjustment is validated against vendor adjusted closes.
  - `data/` is gitignored.
  - Tests and CI run on synthetic data.
- **Rationale:**
  - Adjusted series get restated after the fact.
  - Licences (Tiingo, Yahoo) are personal-use only.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D008 Crypto 16:00 ET snapshot from hourly candles
- **Decision:**
  - Take the close of the hourly bucket ending at 16:00 America/New_York (DST-aware).
  - Weekend and holiday hours fold into the next NYSE session.
  - A unit test guards against lookahead.
- **Rationale:** Coinbase daily candles are labelled by their start time. Their close lands 3-4 hours after the NYSE close, so they leak future information. Using the prior day's candle instead makes returns asynchronous and biases correlation toward zero.
- **Alternative rejected:** daily candles with a one-session lag (kept only as a documented fallback).
- **Status:** accepted (owner said "implement", 2026-10-06).

## D009 Build vs depend
- **Decision:**
  - Build in-house: covariance estimators, HRP, ERC, the backtest engine and metrics.
  - Depend on: cvxpy (convex optimizers), arch (bootstrap, SPA), exchange_calendars.
  - skfolio and PyPortfolioOpt serve as test oracles only.
- **Rationale:**
  - These components are small and transparent, and they are where bugs live.
  - Engines diverge once costs are nonzero (Yin et al. 2026).
- **Alternatives rejected:**
  - vectorbt (Commons Clause licence)
  - cvxportfolio (GPLv3)
  - backtrader (unmaintained)
  - zipline (calendar clashes with 24/7 crypto)
  - Using skfolio end-to-end (hides the maths; its API changes fast)
- **Status:** accepted (owner said "implement", 2026-10-06).

## D010 MVP methods
- **Decision:**
  - Benchmarks: 1/N, 60/40 SPY/IEF.
  - Methods: inverse-vol, min-var (sample vs Ledoit-Wolf), ERC, HRP, max-Sharpe as a cautionary example.
  - Optional extras: CVaR, Schur, HERC, nonlinear shrinkage, NCO.
- **Rationale:** errors in expected returns (μ) dominate with ~15 assets (DeMiguel et al. 2009).
- **Alternative rejected:** Black-Litterman as MVP, because it needs honest views, which we do not have.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D011 Two risk regimes
- **Decision:**
  - Regime U (headline): 10% vol cap, no leverage, residual held in cash.
  - Regime R (comparison): 8% vol target, gross leverage cap 2.0, borrowing at T-bill + 50 bp.
- **Rationale:** min-var and ERC never reach a 10% cap, so a cap alone compares strategies with unequal risk.
- **Alternative rejected:** a single unlevered regime.
- **Status:** accepted (owner, 2026-10-06, Q2).

## D012 Risk budget defaults
- **Decision:**
  - 30% per-asset cap.
  - Crypto capped at 10% in total and 5% per coin.
  - Turnover capped at 50% one-way per rebalance.
  - Vol overlay uses EWMA with λ=0.97 and a 15% deadband.
- **Rationale:** λ=0.94 (~11-day half-life) churns too much at the portfolio level. The crypto caps keep crypto's share of risk bounded given its 60-80% volatility.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D013 Transaction costs: linear only, with a sensitivity sweep
- **Decision:**
  - Linear one-way costs: 2 bp mega-liquid ETFs, 5-10 bp other ETFs, 25 bp crypto (assumes advanced fee tiers).
  - Sweep at 0×/1×/2×/3×, and report the break-even cost.
- **Rationale:** a 3/2-power impact model needs AUM and ADV assumptions and adds no information at showcase scale.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D014 Rebalancing
- **Decision:**
  - Monthly, on the last NYSE session of the month.
  - Signal at close t, execution at close t+1.
  - Sensitivity checks: quarterly rebalancing, and a ±20% relative drift band.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D015 Inference set
- **Decision:**
  - Stationary-bootstrap confidence intervals.
  - Ledoit-Wolf Sharpe-difference test against 1/N and 60/40.
  - PSR and MinTRL.
  - DSR using the complete trial log.
  - PBO via CSCV.
  - Hansen SPA test.
  - CPCV and StepM go in an appendix, demonstrated on synthetic data.
- **Rationale:** CPCV targets ML models with overlapping labels. Causal allocators with 2-4 hyperparameters don't need it for their headline numbers.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D016 Annualization
- **Decision:**
  - √252 everywhere, on the NYSE-aligned series.
  - The risk model scales multi-day returns (Monday crypto returns span the weekend) by elapsed time.
- **Alternative rejected:** mixing √252 and √365.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D017 Hedging MVP
- **Decision:**
  - (1) Volatility targeting.
  - (2) Modeled ES futures beta hedge (spot + carry), with SH as a real-price comparator.
  - (3) Delta-neutral option simulator: BSM, Greeks, gamma/vega/theta attribution, Derman-Kamal error, and a rebalancing-interval × cost sweep. Run on GBM first, then historical SPY.
  - (4) Protective put and collar, using a VIX-to-ATM haircut plus skew slope calibrated against Cboe PPUT/CLL.
  - Every hedge is compared with an equivalent-return static de-risk portfolio.
- **Rationale:**
  - The spec requires (3).
  - VIX already contains the skew premium, so using VIX plus a skew add-on would double-count; calibrating against PPUT/CLL avoids that.
  - Pricing with realized vol ignores the variance risk premium (~4 vol points) and makes hedges look too cheap.
- **Alternatives rejected:**
  - Realized-vol pricing.
  - Real option chains in MVP (paid; upgrade path in `01_data_audit.md`).
- **Optional extras:** trend-following, CPPI, BTC futures with a basis scenario.
- **Status:** accepted (owner, 2026-10-06, Q4).

## D018 Deliverables: static report first, Streamlit second
- **Decision:**
  - The primary deliverable is a static Plotly HTML report on GitHub Pages.
  - Streamlit is an explorer that reads precomputed derived outputs only.
- **Rationale:**
  - Streamlit Community Cloud apps sleep, so a reviewer may hit a cold start.
  - Serving Tiingo-derived price series publicly would be redistribution.
- **Alternatives rejected:** Dash (heavier) and Panel (only useful for a Pyodide static export).
- **Status:** superseded by D021 (owner answer to Q3).

## D019 Stack
- **Decision:**
  - Python 3.12, uv lockfile.
  - Libraries: pandas, numpy, scipy, cvxpy, pyarrow, exchange_calendars, arch, pydantic, plotly, streamlit.
  - Tooling: pytest, ruff, mypy --strict.
  - Exact versions are pinned at M0 from PyPI. No versions are invented here.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D020 Taxes and FX
- **Decision:**
  - Taxes are ignored.
  - No FX conversion is needed (USD base).
  - EFA/EEM dividend withholding and DBC contango are already reflected in the prices.
- **Status:** accepted (owner said "implement", 2026-10-06).

## D021 Publishing: private first, public once verified
- **Decision:**
  - Build and iterate in private: a private repo and a local static report and Streamlit app.
  - Go public (GitHub Pages report, optional hosted Streamlit) only after every milestone check passes and the owner signs off.
  - The public version shows derived outputs only: strategy returns, weights, metrics. It never shows raw vendor prices.
- **Rationale:** the owner's answer to Q3. Licensing constraints still apply at the public stage.
- **Supersedes:** D018. The static-report-first ordering from D018 is kept.
- **Status:** accepted (owner, 2026-10-06).

## D022 Yahoo as interim primary for ETFs until a Tiingo key exists
- **Context:** `TIINGO_API_KEY` is not set in the environment, so Tiingo returns 403. The Yahoo chart API (v8) is reachable and returns split-adjusted close, adjusted close, dividends and splits.
- **Decision:**
  - ETF prices come from the Yahoo chart API, used locally only and never committed.
  - The Tiingo fetcher is implemented and its cross-check runs automatically when the key is present.
  - Until then, ETF validation is internal: our own CRSP-style adjustment from close + dividends + splits is compared with Yahoo's adjusted close, plus session alignment and outlier checks.
  - The report states that the ETF cross-vendor check is pending.
- **Alternatives rejected:**
  - Blocking the build until the key arrives.
  - Stooq (API key behind a CAPTCHA).
- **Status:** accepted (forced by environment; owner can supply key later).

## D023 Implementation details fixed at M0
- **Costs:** one-way 2 bp for SPY/QQQ/IEF/SHY/TLT/GLD/SH, 7 bp for other ETFs, 25 bp for BTC/ETH (`prereg.yaml`).
- **Crypto caps:** the group cap is implied by the per-coin cap (2 × 5% = 10%), so only per-asset caps are enforced.
- **Turnover cap:** when exceeded, trade a fraction cap/turnover of the way to the target. This works for every method, including non-convex ones.
- **Cap enforcement for non-cvxpy methods (inverse-vol, ERC, HRP):**
  - Clip to the cap and redistribute the excess pro rata to uncapped assets, iterating until no weight exceeds its cap.
  - Result: ERC under caps is cap-and-redistribute, not exact constrained ERC.
- **Benchmarks are uncapped:** 1/N and 60/40 (60/40 holds 60% SPY).
- **Max-Sharpe fallback:** if no asset has positive estimated excess return, fall back to min-variance and log it.
- **Holdout end date** fixed at 2026-09-30, so later data cannot change the results.
- **Status:** accepted.

## D024 Crypto cross-source tolerance: reported as FAIL, not loosened
- **Result:** Coinbase (00:00 UTC hourly close) vs Coin Metrics PriceUSD daily returns.
  - The q99 absolute difference is 1.8% for BTC and 2.3% for ETH over the full sample, and 1.3% / 1.8% since 2020. The tolerance set before seeing data was 1%.
  - Return correlation is 0.99.
- **Hypothesis tested:** a timestamp offset. Rejected. The best alignment among all 24 UTC hours is exactly 00:00 UTC (q99 1.33% vs ≥2.7% for any other hour).
- **Interpretation [S]:** a single venue's last trade vs a cross-venue reference rate.
- **Decision:**
  - Keep the check at its pre-set tolerance and report FAIL.
  - The decisive timing check passes: the 16:00 ET snapshot correlates 1.000 same-day with the IBIT/ETHA ETFs, against -0.08/-0.05 lagged.
  - Crypto results are labelled Coinbase-specific.
- **Status:** accepted.

## D025 Inference conventions fixed at M4
- **PSR / MinTRL:** follow López de Prado, Lipton & Zoonekynd (2025). The Sharpe variance is evaluated under H0 (at SR0) with divisor T, not at the observed Sharpe with T-1 (the 2012 form). Verified against the paper's numeric example: PSR 0.987 / 0.939, MinTRL 13.029, SE 0.329.
- **Effective number of trials:** participation ratio of the trial-correlation eigenvalues, a substitute for ONC clustering. Label [S].
- **Ledoit-Wolf Sharpe-difference test:** delta method with a Newey-West Bartlett HAC instead of prewhitened QS. Size checked by simulation: 400 null pairs give a rejection rate in [2%, 9%] at 5%.
- **Library compatibility:** PyPortfolioOpt 1.6.0 breaks on scipy 1.18 (a private attribute was removed). It is monkeypatched in tests only, where it serves as an oracle.
- **Status:** accepted.

## D026 Option-vol calibration: match the mean, report tracking error
- **What was tried first:** minimizing squared monthly return differences against Cboe PPUT.
  - It chose a put multiplier of 0.86, at which the model beat PPUT by 3.0%/yr in-sample.
  - This violates the plan's own rule: if the model beats PPUT, the vol input is too low. Puts priced that way look too cheap.
- **Decision:** calibrate each multiplier so the model's mean monthly return matches the index on development data (method of moments).
  - Put: 1.05 x VIX. In-sample gap -0.08%/yr; out-of-sample (2020+) +1.0%/yr; monthly correlation 0.99.
  - Tracking error (roll timing, 11:00 strikes, VWAP fills, listed-strike rounding) is reported as a diagnostic, not fitted.
- **CLL put cycle fixed to the Cboe methodology [V]:** 3-month puts expire on the Mar/Jun/Sep/Dec cycle (https://cdn.cboe.com/api/global/us_indices/governance/CLL_Methodology.pdf).
- **CLL limitations:**
  - The call multiplier sits at its grid lower bound (0.3), and the model still beats CLL by 0.9%/yr.
  - The cross-roll rule is not modeled.
  - Collar results are labelled low-confidence. Their conclusion (dominated by static de-risk) only gets stronger once that bias is accounted for.
- **Status:** accepted.

## D027 Dashboard scope
- **Decision:** the Streamlit app reads only derived artefacts in `runs/`.
  - Interactive controls: period, regime, strategies, and a cost-multiplier selector (precomputed sensitivity), plus tabs for weights, stress, crypto and hedging.
- **Deviation from plan M8:** vol target and EWMA λ are not interactive. Making them live would mean re-simulating in the app from returns, which breaks the "derived outputs only" rule (D021). They are fixed by `prereg.yaml`.
- **Status:** accepted (owner can request precomputed variants).
