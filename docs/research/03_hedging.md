# Phase 1b: Hedging Overlays

Checked 2026-10-06.

**Labels:**
- **[V]** number seen at the URL.
- **[V-s]** seen only in a search summary; re-check before quoting in the final report.
- **[L]** likely.
- **[S]** judgement.

## Summary table

| Overlay | Free-data feasibility | Cost drag driver | Complexity | Status |
|---|---|---|---|---|
| Volatility targeting (EWMA) | Full | Turnover | Low | **MVP** |
| Beta hedge, modeled ES futures | Full: spot + T-bill - dividend carry | Roll/basis bps parameter; beta-estimation error | Low-Med | **MVP** |
| Inverse ETF (SH) | Full: real traded prices include decay and fees | Daily-reset decay; expense ratio | Low | **MVP comparator** |
| Delta-neutral option simulator | Model-priced only | Discrete-hedge error; rebalancing cost | Med | **MVP**: the spec requires it |
| Protective put / collar | Model-priced only | Premium = variance risk premium (VRP) + skew | Med | **MVP** after the simulator |
| Trend-following overlay | Full | Turnover; whipsaw | Med | Optional |
| CPPI / drawdown control | Full | Whipsaw; cash-lock | Low | Optional |
| BTC futures / options hedge | Partial: basis is time-varying; DVOL free, chains paid | Basis | Med | Optional |

## (a) Options: model-priced, delta-neutral

### Pricing

- **Model:** Black-Scholes-Merton (BSM) on an SPX-equivalent European option with continuous dividend yield q. Do not use American SPY (red-team M4).
- **Rates:** r from DTB3, converted from discount basis.
- **Greeks:** closed form.

### Choosing the volatility input

**The variance risk premium is large.**
- Carr & Wu (2009, *RFS* 22(3)) find strongly negative variance risk premia [V-s].
- Average VIX was 19.59% against 15.50% for subsequent 30-day realized volatility, a gap of about 4.1 vol points over ~35 years (CFA Institute, 2024) [V-s].
- Israelov & Nielsen find the ex-post VRP was positive in every VIX decile [V-s].
- **Implication:** pricing puts with realized volatility makes protection look far too cheap. Never do that without a VRP adjustment.

**VIX is not ATM implied volatility.**
- VIX is a 30-day variance-swap-style strike built from a strip of OTM options, so it sits above ATM IV [V-s].
- Using VIX as ATM vol and then adding a skew premium double-counts (red-team M4).
- **Fix:** fit a VIX-to-ATM haircut plus a skew slope so that the modeled 5%-OTM monthly put tracks the **Cboe PPUT** index (and the collar tracks **CLL**). Report the tracking error.
- If the model beats PPUT, the volatility input is too low.

**Tenor matching:** VIX for 1-month options, VIX3M for 3-month (VIX3M history starts ~2007-12 [L]).

**Sensitivity bands:** run three volatility inputs and show the conclusions survive all of them:
1. realized vol + VRP
2. calibrated VIX
3. calibrated VIX + skew

### Delta-neutral residuals (spec requirement)

**P&L attribution:**
- gamma/theta: ½ΓS²(σ_real² − σ_impl²)dt [L]
- vega: from changes in the volatility input
- explicit residual: vanna, volga, discreteness

**Discrete rebalancing error** (Derman & Kamal):
- std ≈ √(π/4) · vega · σ · √(Δt/T) [V-s]
- so the error shrinks like 1/√N in the number of rebalances.

**Leland (1985) transaction-cost-adjusted volatility:**
- σ̂ = σ√(1 + √(2/π)·k/(σ√δt)) [V-s]
- optional plot.

**Study design:**
- **Phase A:** simulate on GBM paths, where the true answer is known.
- **Phase B:** simulate on historical SPY paths.
- **Sweep:** rebalance interval (1d, 2d, 5d, 10d) against cost against hedge-error standard deviation.

**Daily data limit:** the overnight gap is the whole Δt, so the simulator cannot test intraday hedging.

## (b) Beta-neutral and protective overlays

### Index futures (ES)

**Pricing model:**
- Fair value: F = S·e^{(r−q)T} [V-s] (https://www.cmegroup.com/trading/equity-index/fairvalue.html).
- A short future therefore returns −(SPX total return − r).

**Hedge construction:**
- Hedge ratio = rolling beta (EWMA, or 252-day OLS) computed on t−1 data.
- Roll cost: a bps-per-quarterly-roll parameter.
- Margin: a cash-reserve constraint. Collateral earns r.

**Assessment:** cheapest and most honest overlay, because it pays no VRP.

### Inverse ETF (SH)

- Daily reset, so returns diverge from −1× the index over longer horizons.
- FINRA 09-31 calls these typically unsuitable when held longer than one session [V-s].
- Real prices embed the decay, so SH is used as the empirical comparator to the modeled futures hedge.

### Protective puts: evidence that they are expensive

**Cboe PPUT** (1986 to 2016-05) [V] (https://www.cxoadvisory.com/equity-options/do-protective-equity-index-puts-work-well/):
- excess return 2.5%/yr, alpha −1.8%/yr, beta 0.74
- a 36.5% stock / 63.5% cash mix matched the return with a ~60% higher Sharpe ratio

**Israelov, "Pathetic Protection" (*J. Alt. Inv.* 2019)** [V] (https://hedgefundalpha.com/strategies/pathetic-protection-via-protective-puts/):
- at equal average return, divesting beat puts on drawdown 97-100% of the time

**Israelov & Nielsen** (2006-2014) [V-s]:
- puts cost about 2.5 pp/yr
- Sharpe fell from 0.37 to 0.21

**Cboe's counterpoint** [V] (https://www.cboe.com/insights/posts/benchmark-indices-series-hedging-downside-exposure-with-pput-cll-and-cllz-indices):
- PPUT and the collar indices had beta below 0.75
- PPUT beat the comparison indices by more than 10 pp in 2008 and 2020

**Tail-hedge debate (Universa vs AQR)** [V-s]:
- Universa: crash payoff (+3,612% in March 2020)
- AQR: long-run carry cost outweighs the crash payoffs

**Mandatory benchmark:** every hedge is compared with an **equivalent-return static de-risk** portfolio (stock/cash mix), following the Israelov/CXO method.

### Crypto hedging

- The CME BTC basis swung from about 25% annualized (Feb 2024) to below zero (Mar 2025) [V-s] (CF Benchmarks).
- A spot + carry model with r − q ≈ 0 is therefore wrong for crypto.
- The basis must be a scenario input, so this is optional.
- Deribit DVOL is free; historical option chains are paid [V-s / L].

## (c) Alternatives

### Volatility targeting (Harvey et al. 2018)
- Equity Sharpe rose from 0.40 to 0.48-0.51.
- Effect on bonds and commodities was negligible.
- Left tails were smaller everywhere [V-s].
- **Setting:** λ = 0.97 (half-life ~23 days) rather than 0.94, plus a 10-20% scale deadband to limit churn (red-team B3).

### Trend-following (Hurst, Ooi & Pedersen)
- Positive in 8 of the 10 worst 60/40 drawdowns since 1880.
- Moving 20% of the portfolio into trend lifted Sharpe from 0.38 to 0.46 and cut max drawdown from 62% to 51% [V].
- The ETF-only version will be weaker [S].

### CPPI
- Gap risk and cash-lock (Black & Perold 1992) [V-s].

## Reporting (same for every overlay)

**Cost drag:**
- annualized return, unhedged minus hedged, for the full sample and for calm regimes (VIX below its median)
- options only: premium as % of NAV per year, decomposed into a VRP part and a skew part

**Effectiveness:**
- downside vs upside beta
- max-drawdown reduction per 1% of drag
- 95% CVaR reduction per 1% of drag
- Ulcer index
- returns in each crisis window

**Robustness:**
- volatility-input sensitivity
- cost sweep
- rebalance-interval sweep
- strictly causal inputs (t−1)
