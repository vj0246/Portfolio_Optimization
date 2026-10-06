# Adversarial Review Record

An adversarial reviewer agent (role: senior quant PM) attacked the first draft of the plan. Each objection came with a fix and a counter-argument for the draft. This file records each ruling and how the plan changed.

| # | Priority | Objection | Counter-argument (steelman) | Ruling / change |
|---|---|---|---|---|
| B1 | Blocker | Coinbase candles are labelled by start time. Assigning the D candle to session D leaks 3-4 h of post-close information. Using D-1 makes returns asynchronous, which biases correlation toward 0 | n/a | 16:00 ET snapshot from hourly candles, plus a test (D008) |
| B2 | Blocker | Universe and holdout are contaminated by hindsight (BTC/ETH, the 2022 regime) | Real practitioners hold crypto | Core-14 headline, crypto as an add-on, a pre-registration file, and a "pseudo-OOS" label (D003, D005) |
| B3 | Blocker | A 10% vol target with no leverage compares a 5%-vol ERC portfolio against a 10%-vol 60/40 | Unlevered avoids financing assumptions | Two regimes, U and R (D011) |
| M1 | Major | A 2010 start loses the GFC; a 2.75-year holdout has a Sharpe SE of ~0.6 | VIX3M and crypto are absent before ~2008 | Start 2007-04, holdout 2022+ (D004) |
| M2 | Major | A varying universe confounds strategy skill with universe change | Uses all the data | Fixed headline universe; varying universe as a sensitivity check |
| M3 | Major | CPCV + StepM is overkill for ~8 causal allocators | These tests are themselves teaching content | Minimal set for headline numbers; CPCV/StepM in a synthetic-data appendix (D015) |
| M4 | Major | VIX already contains the skew premium, so VIX plus a skew add-on double-counts | n/a | VIX-to-ATM haircut plus skew slope calibrated against PPUT/CLL (D017) |
| M5 | Major | A hosted app serving Tiingo-derived prices is redistribution | n/a | Public outputs are derived only (D018) |
| M6 | Major | Crypto execution realism; spot ETFs exist from 2024 | n/a | IBIT/ETH-ETF cross-check in the holdout; crypto fee assumption stated |
| m1 | Minor | Square-root impact is meaningless without AUM and ADV | n/a | Linear costs only (D013) |
| m2 | Minor | Annualization, and Monday crypto returns spanning the weekend | n/a | √252 everywhere; elapsed-time scaling (D016) |
| m3-m7 | Minor | Cash as an asset, rebalance calendar, stress table, rolling charts | n/a | Adopted in `plan.md` |
| m8 | Minor | Black-Litterman has no honest views | Popular teaching tool | Deprioritized |

**Reviewer's own caveat, carried forward:** inception dates, the claim that VIX sits above ATM IV, and the Tiingo ToS details were partly from memory. They are re-verified in M1 before being cited in the report.
