# To-do for the owner (manual actions)

Claude cannot do these items. Tick them off as you go.

**To wrap up and end the project, follow [`CLOSEOUT.md`](CLOSEOUT.md).**

## Done

- [x] Answered open questions Q1-Q4 (2026-10-06).
- [x] Said "implement" (2026-10-06). The D012 risk-budget defaults were taken as approved.
- [x] Network access to the data hosts is already open in this environment.

## Recommended next

- [ ] **Read `docs/RESULTS.md` and open `reports/report.html`.**
  - If you want different risk-budget numbers, say so. Changing `prereg.yaml` after the holdout counts as new trials and must be logged in `decisions.md`.
- [ ] **Create a free Tiingo API key** (https://www.tiingo.com) to close the pending ETF cross-vendor check (D022).
  - Store it as the environment variable `TIINGO_API_KEY` in the cloud environment settings: session title bar, then the cloud environment menu, then Edit, then environment variables. Locally, store it in a gitignored `.env`.
  - Never paste it into chat. Then run: `fetch`, `panel`, `validate`.
- [ ] **Make the GitHub repo private** if it is not already (D021).

## Before going public (D021)

- [ ] Confirm the published version shows derived outputs only. The report and app already avoid raw ETF prices, but the report includes a chart of the Cboe PPUT index path and a Coin Metrics-derived validation statistic.
  - Check the Cboe website terms and the Coin Metrics CC BY-NC attribution, or remove those items.
- [ ] Decide on hosting: GitHub Pages for the static report, and Streamlit Community Cloud or a Hugging Face Space for the app.

## Optional

- [ ] Get a FRED API key (`FRED_API_KEY`). Only needed if the CSV endpoint starts rate-limiting.
- [ ] Request LBMA educational data access for a one-off check of GLD against spot gold. That data is never published.
- [ ] Paid upgrades:
  - Real option chains (ORATS $199/mo, or the Alpha Vantage options plan $49.99/mo) would replace the model-priced options and fix the weak CLL fit.
  - Norgate Platinum ($630/yr) for survivorship-free single stocks.
- [ ] Approve any optional scope in `plan.md` section 6, for example CVaR, Schur, HERC, trend-following overlay, CPCV appendix.
