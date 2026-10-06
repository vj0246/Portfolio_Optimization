# Results

Educational use only. Not investment advice. Simulated results do not predict future returns.

All numbers come from `runs/*.json`, produced by the pipeline in the README. The full interactive report is `reports/report.html` (built by `python -m portopt.cli report`).

Settings throughout:
- Universe: core-14 ETFs plus cash.
- Regime U: 10% ex-ante vol cap, no leverage. Regime R: 8% vol target, up to 2x leverage, borrowing at T-bill + 50 bp.
- Base costs: 2 bp for the most liquid ETFs, 7 bp for other ETFs, 25 bp for crypto.
- Sharpe ratios are net of costs and measured over T-bills.

## 1. Protocol actually followed

| Step | What happened |
|---|---|
| Pre-registration | `prereg.yaml` was committed (M0) before any backtest |
| Development, 2008-05 to 2019-12 | 62 configurations, run in both regimes. One configuration per method was selected by net Sharpe in regime U |
| Validation, 2020-21 | One pass. The selections were not changed |
| Holdout, 2022-01 to 2026-09 | Evaluated exactly once, at commit `eca1e5c` (`runs/holdout_done.json`) |
| Trial log | 210 logged simulations across all stages, in `runs/trials.jsonl` |

Selected configurations (method, window, covariance):

| Method | Selected configuration |
|---|---|
| Inverse vol | 252-day window, EWMA covariance |
| ERC | 252-day window, EWMA covariance |
| HRP | 252-day window, EWMA covariance |
| Min variance | expanding window, sample covariance |
| Max Sharpe | expanding window, sample covariance |

## 2. Headline findings

1. **Hyperparameter selection by backtest is mostly noise here.**
   - Development PBO is 0.85: the in-sample best configuration usually lands below the median out of sample.
   - The 62 trials behave like about 1.5 independent bets (eigenvalue participation ratio), because long-only multi-asset portfolios are highly correlated.
2. **No strategy reliably beat equal weight.**
   - Hansen SPA p-values against 1/N: 0.11 in development, 0.45 in validation, 0.67 in the holdout (regime U).
   - The only significant development difference was 60/40 over 1/N (Ledoit-Wolf p = 0.024), which came from the 2009-2019 equity bull market.
3. **The holdout broke the risk-based allocators.**
   - Regime U, 2022-01 to 2026-09:

     | Strategy | Sharpe | CAGR | Max drawdown |
     |---|---|---|---|
     | 1/N | 0.18 | 5.4% | -16.3% |
     | 60/40 | 0.25 | 6.2% | -16.9% |
     | Max Sharpe | 0.16 | 5.2% | -16.2% |
     | Inverse vol | -0.17 | 2.9% | -15.3% |
     | ERC | -0.15 | 3.1% | -14.5% |
     | HRP | -0.40 | 1.9% | -14.0% |
     | Min variance | -0.59 | 1.1% | -12.0% |

   - Min variance, HRP, ERC and inverse vol underperformed 1/N significantly (Ledoit-Wolf p between 0.01 and 0.03).
   - Cause: these methods hold 55-80% Treasuries (see the weights charts). The 2022 rate shock and the positive stock-bond correlation hit exactly the assets they treat as safe.
   - T-bills paid about 4-5%, so 1-3% returns mean negative excess returns.
   - This is the regime-change risk named in the plan, observed in the data.
4. **Risk-based methods did what they promise in equity crises.** Regime U returns:

   | Window | Min variance | ERC | 1/N | 60/40 |
   |---|---|---|---|---|
   | GFC (2008-09 to 2009-03) | -3.0% | -3.8% | -12.1% | -11.0% |
   | COVID (2020-02 to 2020-04) | +1.9% | -1.8% | -8.6% | -8.6% |

   They offered no protection in 2022, when every strategy lost 10-14%.
5. **Leverage (regime R) did not help.** Scaling low-vol portfolios up to an 8% target lowered Sharpe and deepened drawdowns. In development, ERC's max drawdown went from -13.7% to -26.8%, because the vol estimate lags the onset of a crisis.
6. **Costs are not the binding constraint.**
   - At 1x costs, cost drag is 1-13 bp a year (HRP is highest, with turnover of about 1.2 a year). At 3x it is at most about 40 bp.
   - Quarterly rebalancing and a 20% drift band change Sharpe by at most about 0.06 in either direction (max Sharpe falls from 0.66 to 0.60 quarterly).
7. **Crypto add-on (2016-05 to 2026-09, Coinbase prices).**
   - Adding BTC/ETH raised Sharpe for most methods (1/N from 0.40 to 0.69; inverse vol from 0.27 to 0.41, p = 0.03).
   - Drawdowns deepened (1/N from -19.5% to -24.2%).
   - The methods differed in how much crypto they held: min variance allocated about 0% to crypto, while max Sharpe averaged 7%.
   - This is hindsight-selected and Coinbase-specific (D003, D024). Treat it as illustrative.

## 3. Hedging overlay

**Option model calibration** (D017, D026). Implied vol = 1.05 x VIX for 1-month 5% OTM puts. The multiplier was fitted to match the mean return of the Cboe PPUT index over 2007-2019.

| Comparison | Mean return gap | Monthly correlation |
|---|---|---|
| PPUT, in-sample | -0.08% / yr | 0.97 |
| PPUT, out-of-sample (2020+) | +1.0% / yr (model slightly cheap) | 0.99 |
| CLL collar | call multiplier hits its 0.3 bound; model still +0.9% / yr above the index | 0.85 |

The collar results are low-confidence.

**Delta-hedged long ATM put** (SPY, 2007-2026), annual P&L per $1 notional:
- **Net result:** -3.2% (vol input VIX x 0.9) to -6.0% (VIX x 1.0). This is the variance risk premium paid by a long-gamma position.
- **Attribution:** theta -13.4% against gamma +11.2%.
- **Rebalancing frequency:** going from daily to every 10 days raises P&L volatility from 2.5% to 4.4% a year and lowers hedging cost from 0.42% to 0.14%. This matches the Derman-Kamal trade-off.
- **Model check:** on GBM, Monte Carlo hedge error matches Derman-Kamal within 7% across 5-252 rebalances.

**Portfolio overlays** (regime U, full sample). Each is compared with an equal-CAGR static stock/cash mix:

| Overlay on 60/40 | CAGR | Max drawdown | Static mix max drawdown | Read |
|---|---|---|---|---|
| None | 7.3% | -19.1% | n/a | |
| Futures beta hedge | 1.8% | -14.8% | -1.0% | Worse than holding cash |
| SH inverse ETF | 1.4% | -15.9% | ~0% | Futures hedge plus about 40 bp / yr of decay and fees |
| Protective put | 6.2% (116 bp drag) | -16.8% | -15.3% | Better tail (CVaR 0.90% vs 1.05%), worse drawdown than the static mix |
| Collar | 4.7% (374 bp drag) | -15.0% | -8.7% | Dominated by the static mix even though the model flatters it |

Takeaways:
- In this sample, beta hedges cost the equity premium and did not remove the bond-driven 2022 drawdown.
- Puts helped in fast crashes (60/40 COVID window: +2.6% vs -8.6% unhedged) but not in the 2022 grind (-14.4% vs -13.1%).
- These results agree with the literature in `docs/research/03_hedging.md`: protection is expensive, and de-risking is a tough benchmark to beat.

## 4. What is verified, and what is not

**Verified:**

| Check | Result |
|---|---|
| Unit tests | 40 passing |
| Optimizer oracles | Agree with sklearn, PyPortfolioOpt and skfolio |
| Engine golden case | Hand-computed case matches to 1e-14 |
| Engine cross-check | Matches `bt` at zero cost to 1e-10 |
| No-lookahead | Holds for 4 methods |
| PSR / MinTRL | Reproduce the López de Prado, Lipton & Zoonekynd (2025) numeric example |
| PBO and Sharpe-test calibration | Behaves correctly on planted-truth data |
| BSM pricing | Put-call parity, Hull textbook values, Greeks match finite differences |
| Crypto 16:00 ET snapshot | Correlation 1.000 same-day with IBIT/ETHA |
| Report | Rebuilds byte-identically |

**Not verified:**
- The ETF cross-vendor check (needs `TIINGO_API_KEY`, D022).
- Coinbase vs Coin Metrics within the pre-set 1% tolerance: reported as FAIL (D024).
- CLL replication quality.
- Statistical power: with about 4.75 years of holdout, Sharpe standard errors are about 0.45, so most pairwise differences cannot be resolved.
