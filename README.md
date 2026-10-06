# Portfolio Optimization Showcase

A multi-asset portfolio optimization showcase covering equities, ETFs, bonds, gold and crypto. It includes pre-registered walk-forward backtesting, statistical inference on the results, and a hedging overlay.

> **Educational use only. Not investment advice.**

**Status:** milestones M0-M8 are implemented. Findings are in [`docs/RESULTS.md`](docs/RESULTS.md).

| To find... | Read... |
|---|---|
| Milestones and verification checks | [`plan.md`](plan.md) |
| Every design decision, with alternatives rejected | [`decisions.md`](decisions.md) |
| Research notes (Phases 0-1) | [`docs/research/`](docs/research/) |
| Latest data validation output | [`docs/validation_report.md`](docs/validation_report.md) |
| Manual actions for the owner | [`todo.md`](todo.md) |

## Reproduce

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/). Vendor data is never committed, for licensing reasons, so you fetch it yourself.

```bash
uv sync --all-extras
uv run python -m portopt.cli fetch       # raw data -> data/raw + data/manifest.jsonl (SHA-256)
uv run python -m portopt.cli panel       # curated, NYSE-aligned panel -> data/curated
uv run python -m portopt.cli validate    # -> docs/validation_report.md
uv run python -m portopt.cli dev         # development grid, selection, PBO/DSR
uv run python -m portopt.cli validation  # one pass on 2020-2021
uv run python -m portopt.cli holdout     # ONE evaluation (guarded); --force must be logged in decisions.md
uv run python -m portopt.cli extras      # sensitivity, stress, crypto add-on
uv run python -m portopt.cli hedging     # option calibration, delta hedging, overlays
uv run python -m portopt.cli report      # -> reports/report.html (deterministic)
uv run streamlit run app/streamlit_app.py
```

Checks: `uv run pytest`, `uv run ruff check .`, `uv run mypy`.

**Optional:** set `TIINGO_API_KEY` in the environment to enable the cross-vendor ETF check (D022). Never commit keys.

## Layout

```
src/portopt/data/     fetchers, raw store + manifest, alignment, validation
src/portopt/risk.py   covariance estimators       optimize.py  allocation methods
src/portopt/backtest.py  walk-forward engine      metrics.py / inference.py
src/portopt/research.py  pre-registered stages    hedging/  BSM, options, overlays, study
src/portopt/report.py    static HTML report       app/      Streamlit explorer
prereg.yaml           pre-registration (committed before the first backtest)
```
