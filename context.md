# Project Context

## What this is

An educational showcase of multi-asset portfolio optimization. It covers equities, ETFs, bonds, gold and crypto. The aim is to maximize risk-adjusted return under an explicit risk budget, and to add a hedging overlay on top.

There is no real portfolio. Sample portfolios are built from a documented ETF universe.

**This is not investment advice.**

## Owner's default assumptions

- US market, USD base, daily frequency.
- Free or low-cost data.
- Options are model-priced in the MVP.

## Current phase

- Phase 2 (plan) is complete and **awaiting approval**.
- No code may be written until the owner says "implement".

## Where things live

| File | Purpose |
|---|---|
| `plan.md` | Milestones M0-M8 with verification checks, splits, metrics, risk budget |
| `decisions.md` | Every decision with its rationale and the alternatives rejected (D001+) |
| `todo.md` | Manual actions the owner must take: API keys, network allowlist, answers to open questions |
| `docs/research/01_data_audit.md` | Phase 0: sources, licensing, defects, validation tolerances, storage |
| `docs/research/02_methods.md` | Phase 1a: allocation methods, libraries, constraints |
| `docs/research/03_hedging.md` | Phase 1b: hedging overlays, cost drag, feasibility |
| `docs/research/04_validation.md` | Phase 1c: pitfalls, metric definitions, inference protocol |
| `docs/research/05_red_team.md` | Adversarial review and the plan changes it forced |

## How the research was done

- Four parallel research agents covered data, methods, hedging and validation.
- An adversarial reviewer agent then attacked the draft plan.
- Claims carry labels:
  - **[V]** verified: source seen
  - **[V-s]** seen only in a search summary
  - **[L]** likely
  - **[S]** speculation or judgement
- Anything labelled [V-s] or [L] must be re-checked before it appears in the final report.

## Open questions

Q1-Q4 were answered on 2026-10-06; see D003, D011, D017 and D021. Still pending: the owner's sign-off on the risk-budget numbers (D012), the API key and network setup, and the word "implement".

## Status of pending items

| Item | Status |
|---|---|
| Cross-source data validation | Deferred to M1 (needs code) |
| Exact library versions | Pinned at M0 from PyPI |
| ETF inception dates | Verified in M1 |
