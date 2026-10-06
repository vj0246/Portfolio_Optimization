# To-do for the owner (manual actions)

Claude cannot do these items. Tick them off as you go.

## Before "implement" (blocking)

- [ ] **Review `plan.md` and `decisions.md`, then answer the open questions.**
  - Q1: Should the headline universe be core-14 ETFs with crypto as a separate add-on, or should crypto be in the headline?
  - Q2: Run both risk regimes (unlevered and risk-matched with leverage), or unlevered only?
  - Q3: Publish publicly (static report on GitHub Pages, derived outputs only), or keep everything private and local?
  - Q4: Options scope: simulator plus put/collar calibrated to PPUT, or simulator only?
- [ ] **Confirm or change the risk-budget numbers** in D012:
  - 10% vol cap
  - 30% per-asset cap
  - crypto capped at 10% in total and 5% per coin
  - 50% turnover cap
- [ ] **Create a free Tiingo account and API key**: https://www.tiingo.com
  - Store it as the environment variable `TIINGO_API_KEY` in the cloud environment settings: session title bar, then the cloud environment menu, then Edit, then environment variables or API credentials. Locally, store it in a `.env` file, which will be gitignored.
  - **Never paste the key into chat or commit it.** A new session picks up environment changes.
- [ ] **Allow network access to the data hosts.** In the environment settings, open Network access and choose Custom. Keep the package-manager defaults and add:
  - `api.tiingo.com`
  - `api.exchange.coinbase.com`
  - `community-api.coinmetrics.io`
  - `fred.stlouisfed.org`
  - `cdn.cboe.com`
  - `query1.finance.yahoo.com`
  - `query2.finance.yahoo.com`

  Docs: https://code.claude.com/docs/en/cloud-environments#network-access
- [ ] **Say "implement"** to start M0.

## Optional

- [ ] Get a FRED API key and store it as `FRED_API_KEY`. Only needed if the plain FRED CSV download turns out to be rate-limited.
- [ ] Decide whether the repo will be public or private. This affects D018 and licensing.
- [ ] Request LBMA educational data access for a one-off check of GLD against spot gold. That data is never published.
- [ ] Paid upgrades, only if you want real options or single-stock data:
  - ORATS ($199/mo) or the Alpha Vantage options plan ($49.99/mo)
  - Norgate Platinum ($630/yr) for survivorship-free US stocks
- [ ] Approve any optional scope listed in `plan.md` §6.
