"""Typed loader for prereg.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[2]

Window = int | Literal["expanding"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Universe(_Strict):
    core: list[str]
    crypto: list[str]
    hedge_instruments: list[str]


class Splits(_Strict):
    data_start: str
    burn_in_sessions: int
    development_end: str
    validation_start: str
    validation_end: str
    holdout_start: str
    holdout_end: str


class Rebalance(_Strict):
    frequency: Literal["monthly", "quarterly"]
    sensitivity: list[str]


class Grid(_Strict):
    methods: list[str]
    benchmarks: list[str]
    windows: list[Window]
    covariances: list[str]
    selection_metric: str


class RegimeU(_Strict):
    vol_cap: float
    leverage_cap: float


class RegimeR(_Strict):
    vol_target: float
    leverage_cap: float
    borrow_spread_bps: float


class RiskBudget(_Strict):
    per_asset_cap: float
    crypto_per_asset_cap: float
    turnover_cap: float
    overlay_ewma_lambda: float
    overlay_deadband: float
    regime_u: RegimeU
    regime_r: RegimeR
    cov_ewma_lambda: float


class Costs(_Strict):
    default: float
    overrides: dict[str, float]
    multipliers: list[float]

    def bps(self, symbol: str) -> float:
        return self.overrides.get(symbol, self.default)


class Inference(_Strict):
    bootstrap_reps: int
    pbo_blocks: int
    spa_reps: int


class Hedging(_Strict):
    futures_roll_bps_per_quarter: float
    beta_ewma_lambda: float
    put_moneyness: float
    calibration_end: str


class Prereg(_Strict):
    seed: int
    universe: Universe
    splits: Splits
    rebalance: Rebalance
    grid: Grid
    risk_budget: RiskBudget
    costs_bps_one_way: Costs
    inference: Inference
    hedging: Hedging
    stress_windows: dict[str, tuple[str, str]]


def load_prereg(path: Path | None = None) -> Prereg:
    p = path or ROOT / "prereg.yaml"
    with p.open() as f:
        return Prereg.model_validate(yaml.safe_load(f))
