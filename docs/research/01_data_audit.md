# Phase 0: Data Audit

Checked 2026-10-06. No project code was written or run for this audit.

**Labels:** **[V]** verified on a primary or vendor page (URL given). **[L]** likely: secondary source or well-known practice, re-check before relying on it. **[S]** speculation or design judgement.

## 1. Source evaluation by asset class

### 1.1 US equities and ETFs

| Source | Coverage | Adjustment | Limits | Licence | Known defects | Cost |
|---|---|---|---|---|---|---|
| **Tiingo** (recommended primary) | 30+ yr history | CRSP method. Returns raw OHLC, adjusted OHLC, `divCash` and `splitFactor` [V] | Free tier: 50 req/hr, 1,000/day, 500 unique symbols/month [V] | Internal or personal use only, no redistribution [V] | EOD data ready about 17:30 ET, with corrections until 20:00 ET [V] | Free; Power plan $30/mo [V] |
| **yfinance / Yahoo** (secondary, local only) | Long history | CRSP-style: dividend multiplier is 1 - div / prior close [V]. `Close` is split-adjusted only, `Adj Close` also includes dividends [L] | Unpredictable rate limits; IP blocks reported in 2025 [L] | Yahoo ToS prohibits automated collection without permission [V]. Personal use only | Bad ticks, missing or duplicate dividends; ships a `repair=True` option [V]. A reported gap on 2025-11-05 [L] | Free |
| Stooq | Long history | Adjusted only [L] | API key behind a CAPTCHA since Mar 2026, and the pandas-datareader reader is broken [V] | Unclear | Bulk endpoint returned 503 | Free |
| Alpha Vantage | | Adjusted daily series are premium-only [V] | 25 req/day [V] | | | $49.99/mo and up [V] |
| Massive (formerly Polygon) | Free tier: 2 yr EOD only [V] | | 5 calls/min [V] | Individual use only [V] | | $29 to $199/mo [V] |
| Norgate | From 1990, includes delisted securities and index constituents [V] | | | Commercial | | Platinum $630/yr [V] |
| CRSP via WRDS | Gold standard | | | Institutional only [L] | Moved to the CIZ format in 2025 [V] | Institutional |

### 1.2 Treasury yields and bond ETFs

- MVP needs only a risk-free rate (DTB3, cross-checked against DGS3MO). The full curve is optional, used only if the futures carry model needs it.
- **Treasury.gov daily par yield curve** (primary if the curve is used): tenors from 1M to 30Y [V]. A 1.5M tenor was added 2025-02-18, so it is NaN before that date [L]. Public domain [L].
- **FRED DGS1MO through DGS30** (secondary): mirror the H.15 release. FRED API terms require a "not endorsed" notice [V]. Rate limit about 120 req/min [L].
- **Bond ETFs** (TLT, IEF, SHY, LQD, HYG, TIP): handled like equities. They pay monthly distributions, so dividend handling is critical: expect 12 distributions per year.

### 1.3 Gold

- **The LBMA gold price is not freely usable.** FRED deleted all ICE Benchmark Administration series on 2022-01-31 [V]. LBMA moved its historical tables behind a members' portal on 2025-11-24; use requires a licence or approved educational status [V].
- **Proxy: GLD** (NAV based on the LBMA PM price). Expense drag: GLD 0.40%/yr, IAU 0.25%/yr [L]. Avoid continuous futures (GC=F), which carry roll artefacts [L].

### 1.4 Crypto

| Source | Coverage | Limits | Licence | Notes |
|---|---|---|---|---|
| **Coinbase Exchange candles** (primary) | BTC-USD from about 2015 [L]; true USD pairs | 300 candles per request; days with no trades are missing [V] | Public API | Paginate to build full history |
| **Coin Metrics Community** (secondary) | Long PriceUSD history [L] | 10 req per 6 s [V] | CC BY-NC 4.0 [V] | Reference-rate methodology |
| CoinGecko Demo | Last 365 days only on the free key [V] | 10k calls/month [V] | Attribution required | Not enough history |
| Binance | | api.binance.com returns HTTP 451 from US IPs (observed) | | Prices are USDT pairs, not USD |
| Kraken | Last 720 candles only via API [V] | | | |
| CryptoCompare / CoinDesk | Free tier retired 2026-05-21 [L] | | | Drop |

**Timestamp alignment (red-team blocker B1).** Coinbase `/candles` timestamps mark the bucket START [V] (https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles).

- The daily candle labelled D closes at 00:00 UTC on D+1. That is 20:00 EDT (19:00 EST) on D, which is 3-4 h **after** the NYSE close.
- Assigning it to session D therefore leaks post-close information.
- Using the D-1 candle instead avoids the leak but makes crypto and equity returns asynchronous. That biases crypto-equity correlation toward zero and flatters crypto as a diversifier.

**Fix:** build a 16:00 America/New_York snapshot from **hourly** candles. Take the close of the hourly bucket ending at 16:00 ET, DST-aware. Fold weekend and holiday hours into the next NYSE session. A unit test asserts that no crypto timestamp falls after the close of the session it is assigned to.

**Cross-check, 2024 onward:** spot ETFs exist (IBIT/FBTC from Jan 2024, ETH ETFs from Jul 2024 [L]). Compare snapshot returns against them during the holdout.

**Defects** (all of these change results if ignored):
- Every exchange prints its own price.
- USDT is not USD.
- Crypto trades 24/7 and daily bars close at 00:00 UTC.
- Reported volume is unreliable: about 95% of BTC volume was found fake in Bitwise's 2019 SEC filing [V], so never use free-feed volume as a liquidity measure.

### 1.5 Macro and the risk-free rate

- **FRED** (CPI, UNRATE, T10Y2Y, VIXCLS). Macro series are revised after release; ALFRED vintages give point-in-time values [L].
- **Risk-free rate:**
  - DTB3 (from 1954) is a discount-basis rate, so convert it to an investment yield before turning it into a daily rate [V]. DGS3MO is an alternative.
  - SOFR (from 2018) serves as a modern cross-check [V].
- **Ken French data library:** moved to CRSP CIZ in Jan 2025, and monthly returns are now compounded from daily returns [V]. **Pin the release month.**
- **Cboe:** free VIX daily CSV from 1990 [V]. VIX3M from 2007-12-04 [L].

### 1.6 Options

**What free sources cannot provide:**
- historical end-of-day chains, including expired contracts
- historical bid/ask
- historical implied-volatility surfaces
- historical Greeks

yfinance gives only today's chain, often with stale bid/ask [L]. The Massive free tier is EOD aggregates only, with no quotes [V].

**MVP:** model-priced options (Black-Scholes-Merton) using the Cboe VIX / VIX3M indices as the volatility input, plus a skew add-on band. Calibrate against the Cboe PPUT and CLL strategy indices, which are free. See `03_hedging.md`.

**Upgrade path (vendor-page prices [V]; content details [L]):**

| Vendor | Price | What you get |
|---|---|---|
| Alpha Vantage `HISTORICAL_OPTIONS` | $49.99/mo plan | Full chain by date, 15+ yr, IV and Greeks |
| Massive Options Developer / Advanced | $79/mo / $199/mo | 4 yr of trades / 5+ yr including quotes |
| ORATS Delayed Data API | $199/mo | EOD strikes from 2007, bid/ask taken 14 min before the close, smoothed IV surface |
| Databento OPRA | Usage-based, $125 free credit | Raw OPRA ticks; you compute IV yourself |
| OptionMetrics IvyDB | Academic access via WRDS | Price unverified |

## 2. Survivorship bias

No credible free survivorship-free US single-stock universe exists [L]. **Decision: use an ETF and crypto universe** of long-lived instruments chosen ex ante. This sidesteps delisting bias but leaves selection bias, which must be disclosed.

Paid upgrade path for single stocks: Norgate Platinum ($630/yr [V]), Sharadar (price unverified), or CRSP.

## 3. Cross-source validation protocol (runs in Milestone M1)

This step needs code, so per the no-code-before-"implement" rule it is deferred to M1.

Instruments: SPY, TLT, GLD, BTC-USD, plus the 10Y yield.

| Check | Tolerance |
|---|---|
| Session alignment against the XNYS calendar (`exchange_calendars`) | 0 missing or extra sessions |
| Raw close, primary vs secondary | Relative diff ≤ 0.05% on 99% of days; none > 0.5% |
| Adjusted daily total return | Abs diff ≤ 5 bp on 99% of days; annualised TR diff ≤ 10 bp/yr |
| Corporate actions | Dividend amounts and ex-dates match exactly; split ratios match exactly; TLT has 12 distributions/yr |
| Outliers | Flag \|r\| > 8σ (rolling 60d) or > 15% for an ETF; repeated close > 3 days; zero or NaN prices |
| Yields, Treasury vs FRED | ±1 bp |
| GLD vs LBMA (only if educational access is granted) | Tracking diff ≈ expense ratio ± 0.2%/yr |
| Crypto, Coinbase vs Coin Metrics | Daily return diff ≤ 1% on 99% of days (looser because snapshot times differ) |

These tolerances are [S] design choices, to be revisited after the first run.

## 4. Storage and provenance

```
data/raw/{source}/{symbol}/{fetch_date}.parquet   # immutable, as fetched: unadjusted OHLCV
data/raw/{source}/{symbol}/actions_{fetch_date}.parquet  # dividends, splits
data/curated/                                      # our own CRSP-style adjustment
data/validated/                                    # cross-checked panel used by backtests
data/manifest.jsonl                                # one line per raw file
```

Each manifest line records:
- source, endpoint, library version
- fetch time (UTC) and request parameters
- adjustment method
- licence tag
- SHA-256 of the file
- vendor as-of date (for example the Ken French release month)

**Licence gating:** `data/` is gitignored. Only public-domain data (Treasury, most of FRED) and derived statistics may be published. Reproducibility comes from the fetch scripts plus manifest hashes, and tests run on a synthetic dataset.

## 5. Top data risks

1. **Free-source fragility and licensing.** In 2025-26, Yahoo's terms, Stooq's new API key, the CryptoCompare shutdown and the LBMA paywall all made free sources less dependable. Mitigation: multiple sources, a local cache, and never redistributing vendor data.
2. **Adjustment restatement.** Adjusted series are rewritten every time a dividend is paid. Mitigation: store raw prices plus corporate actions, compute the adjustment ourselves, and pin data versions.
3. **Calendar and price-definition mismatch.** Crypto closes at 00:00 UTC, some feeds quote USDT, DTB3 is on a discount basis, and the 1.5M tenor starts in 2025. Each silently biases covariance estimates and Sharpe ratios. Mitigation: an explicit alignment layer with tests.
