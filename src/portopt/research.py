"""Pre-registered research protocol (plan.md section 3-4, prereg.yaml).

Stages, run in order:
  dev        grid over methods x windows x covariances, development period only; selects one
             configuration per method by net Sharpe (regime U, base costs)
  validation selected configurations, validation period, once
  holdout    selected configurations, holdout period, ONCE (guarded by runs/holdout_done.json)
  extras     descriptive full-sample runs: cost/rebalance sensitivity, crypto add-on, stress tests

Every simulated configuration is appended to runs/trials.jsonl (the DSR trial count).
"""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from portopt import inference as inf
from portopt import metrics as mt
from portopt.backtest import (
    Rebalance,
    Result,
    SimConfig,
    StrategySpec,
    Targets,
    compute_targets,
    simulate,
)
from portopt.config import ROOT, Prereg
from portopt.data.panel import Panel, load_panel
from portopt.data.store import DATA_DIR
from portopt.risk import estimate_cov, risk_contributions

log = logging.getLogger(__name__)
RUNS = ROOT / "runs"


# ---------------------------------------------------------------- helpers


def _git_sha() -> str:
    out = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return out.stdout.strip()


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _log_trial(
    stage: str, spec: StrategySpec, cfg: SimConfig, freq: str, universe: str, m: dict[str, float]
) -> None:
    payload = {"spec": asdict(spec), "cfg": asdict(cfg), "freq": freq, "universe": universe}
    entry = {
        "time_utc": datetime.now(UTC).isoformat(),
        "stage": stage,
        "name": spec.name,
        "config_hash": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[
            :16
        ],
        "git_sha": _git_sha(),
        "data_hash": _file_sha(DATA_DIR / "curated" / "returns.parquet"),
        **payload,
        "metrics": m,
    }
    RUNS.mkdir(exist_ok=True)
    with (RUNS / "trials.jsonl").open("a") as f:
        f.write(json.dumps(entry, default=str) + "\n")


def grid_specs(p: Prereg) -> list[StrategySpec]:
    specs = [StrategySpec(b) for b in p.grid.benchmarks]  # type: ignore[arg-type]
    for m in p.grid.methods:
        for w in p.grid.windows:
            for c in p.grid.covariances:
                specs.append(StrategySpec(m, w, c))  # type: ignore[arg-type]
    return specs


def regime_cfg(p: Prereg, regime: str, cost_multiplier: float = 1.0) -> SimConfig:
    rb = p.risk_budget
    if regime == "U":
        return SimConfig(
            "U",
            rb.regime_u.vol_cap,
            rb.regime_u.leverage_cap,
            0.0,
            rb.overlay_ewma_lambda,
            rb.overlay_deadband,
            rb.turnover_cap,
            cost_multiplier,
        )
    if regime == "R":
        return SimConfig(
            "R",
            rb.regime_r.vol_target,
            rb.regime_r.leverage_cap,
            rb.regime_r.borrow_spread_bps,
            rb.overlay_ewma_lambda,
            rb.overlay_deadband,
            rb.turnover_cap,
            cost_multiplier,
        )
    return SimConfig("none", turnover_cap=1.0, cost_multiplier=cost_multiplier)


class Context:
    """Panel slices, caps and costs for one universe."""

    def __init__(
        self, p: Prereg, panel: Panel, assets: list[str], start: str | None = None
    ) -> None:
        self.p = p
        r = panel.returns[assets]
        if start is not None:
            r = r.loc[start:]
        r = r.dropna()
        self.returns = r
        self.rf = panel.rf.loc[r.index]
        self.excess = r.sub(self.rf, axis=0)
        self.market = panel.returns["SPY"].loc[r.index]
        crypto = set(p.universe.crypto)
        self.caps = np.array(
            [
                p.risk_budget.crypto_per_asset_cap if a in crypto else p.risk_budget.per_asset_cap
                for a in assets
            ]
        )
        self.cost_bps = np.array([p.costs_bps_one_way.bps(a) for a in assets])
        self._targets: dict[tuple[StrategySpec, str, str], Targets] = {}

    def targets(self, spec: StrategySpec, freq: Rebalance, end: str) -> Targets:
        key = (spec, freq if freq != "monthly_band" else "monthly", end)
        if key not in self._targets:
            self._targets[key] = compute_targets(
                spec,
                self.excess,
                self.caps,
                key[1],
                self.p.risk_budget.cov_ewma_lambda,
                pd.Timestamp(end),
            )
        return self._targets[key]

    def run(
        self,
        spec: StrategySpec,
        regime: str,
        end: str,
        cost_mult: float = 1.0,
        freq: Rebalance = "monthly",
    ) -> Result:
        cfg = regime_cfg(self.p, regime, cost_mult)
        return simulate(
            self.targets(spec, freq, end),
            self.returns,
            self.rf,
            self.cost_bps,
            cfg,
            freq,
            end=pd.Timestamp(end),
        )


def evaluate(res: Result, ctx: Context, start: str, end: str) -> dict[str, float]:
    net = res.net.loc[start:end]
    return mt.summary(net, ctx.rf, ctx.market, res.gross, res.turnover.loc[start:end])


def _save_returns(name: str, frame: pd.DataFrame) -> None:
    RUNS.mkdir(exist_ok=True)
    frame.to_parquet(RUNS / f"{name}.parquet")


def _write_json(name: str, obj: Any) -> None:
    RUNS.mkdir(exist_ok=True)
    (RUNS / f"{name}.json").write_text(json.dumps(obj, indent=2, default=float))


def _inference_block(
    p: Prereg,
    nets: pd.DataFrame,
    rf: pd.Series,
    selected: list[str],
    trial_srs: np.ndarray,
    n_trials: float,
    n_eff: float,
) -> dict[str, Any]:
    """Bootstrap CI, PSR, MinTRL, DSR, LW tests vs benchmarks and haircut, per selected strategy."""
    out: dict[str, Any] = {}
    ex = nets.sub(rf.loc[nets.index], axis=0)
    years = len(nets) / mt.PPY
    for name in selected:
        x = ex[name].to_numpy()
        sr_d = float(x.mean() / x.std(ddof=1))
        lo, hi, block = inf.bootstrap_sharpe_ci(x, p.inference.bootstrap_reps, p.seed)
        from scipy import stats

        g3, g4 = float(stats.skew(x)), float(stats.kurtosis(x, fisher=False))
        row: dict[str, Any] = {
            "sharpe": sr_d * np.sqrt(mt.PPY),
            "ci95": [lo, hi],
            "block": block,
            "psr0": inf.psr(sr_d, 0.0, len(x), g3, g4),
            "min_trl_years": inf.min_trl(sr_d, 0.0, g3, g4) / mt.PPY,
            "haircut_sharpe": inf.haircut_sharpe(sr_d * np.sqrt(mt.PPY), years, int(n_trials)),
        }
        if len(trial_srs) > 1:
            row["dsr_raw_n"], row["sr0_raw_n"] = inf.dsr(x, trial_srs, n_trials)
            row["dsr_eff_n"], row["sr0_eff_n"] = inf.dsr(x, trial_srs, n_eff)
            row["sr0_raw_n"] *= np.sqrt(mt.PPY)
            row["sr0_eff_n"] *= np.sqrt(mt.PPY)
        for bench in ("equal_weight", "sixty_forty"):
            if bench in ex and bench != name:
                d, se, pv = inf.lw_sharpe_diff(x, ex[bench].to_numpy())
                row[f"lw_vs_{bench}"] = {"diff": d, "se": se, "p": pv}
        out[name] = row
    models = [s for s in selected if s != "equal_weight"]
    out["_spa_vs_equal_weight"] = inf.spa_test(
        ex["equal_weight"].to_numpy(), ex[models].to_numpy(), p.inference.spa_reps, p.seed
    )
    return out


# ---------------------------------------------------------------- stages


def stage_dev(p: Prereg) -> dict[str, Any]:
    panel = load_panel()
    ctx = Context(p, panel, p.universe.core)
    end = p.splits.development_end
    specs = grid_specs(p)
    nets: dict[str, dict[str, pd.Series]] = {"U": {}, "R": {}}
    metrics: dict[str, dict[str, dict[str, float]]] = {"U": {}, "R": {}}
    for k, spec in enumerate(specs):
        for regime in ("U", "R"):
            res = ctx.run(spec, regime, end)
            start = str(res.net.index[0].date())
            m = evaluate(res, ctx, start, end)
            _log_trial("dev", spec, regime_cfg(p, regime), "monthly", "core", m)
            nets[regime][spec.name] = res.net
            metrics[regime][spec.name] = m
        log.info(
            "dev %d/%d %s sharpe_U=%.3f",
            k + 1,
            len(specs),
            spec.name,
            metrics["U"][spec.name]["sharpe"],
        )
    selected: dict[str, str] = {b: b for b in p.grid.benchmarks}
    for method in p.grid.methods:
        cands = {n: m for n, m in metrics["U"].items() if n.startswith(method + "|")}
        selected[method] = max(cands, key=lambda n: cands[n]["sharpe"])
    for regime in ("U", "R"):
        _save_returns(f"dev_net_{regime}", pd.DataFrame(nets[regime]))
    dev_u = pd.DataFrame(nets["U"])
    ex = dev_u.sub(ctx.rf.loc[dev_u.index], axis=0)
    trial_srs = (ex.mean() / ex.std(ddof=1)).to_numpy()
    n_eff = inf.effective_n(dev_u)
    pbo, logits = inf.pbo_cscv(dev_u, p.inference.pbo_blocks)
    infer = _inference_block(
        p, dev_u, ctx.rf, list(selected.values()), trial_srs, len(specs), n_eff
    )
    out = {
        "period": [str(dev_u.index[0].date()), end],
        "n_trials": len(specs),
        "n_eff": n_eff,
        "pbo": pbo,
        "pbo_logits": logits.tolist(),
        "selected": selected,
        "metrics": metrics,
        "inference": infer,
    }
    _write_json("dev", out)
    return out


def _selected(p: Prereg) -> dict[str, str]:
    path = RUNS / "dev.json"
    if not path.exists():
        raise RuntimeError("run the dev stage first")
    sel: dict[str, str] = json.loads(path.read_text())["selected"]
    return sel


def spec_from_name(name: str) -> StrategySpec:
    if "|" not in name:
        return StrategySpec(name)  # type: ignore[arg-type]
    method, window, cov = name.split("|")
    w: int | str = int(window) if window.isdigit() else window
    return StrategySpec(method, w, cov)  # type: ignore[arg-type]


def _evaluate_selected(p: Prereg, stage: str, start: str, end: str) -> dict[str, Any]:
    panel = load_panel()
    ctx = Context(p, panel, p.universe.core)
    sel = _selected(p)
    names = list(sel.values())
    out: dict[str, Any] = {"period": [start, end], "selected": sel, "metrics": {}, "inference": {}}
    for regime in ("U", "R", "none"):
        nets = {}
        out["metrics"][regime] = {}
        for name in names:
            if regime == "none" and name not in p.grid.benchmarks:
                continue
            spec = spec_from_name(name)
            res = ctx.run(spec, regime, end)
            m = evaluate(res, ctx, start, end)
            _log_trial(stage, spec, regime_cfg(p, regime), "monthly", "core", m)
            out["metrics"][regime][name] = m
            nets[name] = res.net.loc[start:end]
        frame = pd.DataFrame(nets)
        _save_returns(f"{stage}_net_{regime}", frame)
        if regime != "none":
            out["inference"][regime] = _inference_block(p, frame, ctx.rf, names, np.array([]), 1, 1)
    _write_json(stage, out)
    return out


def stage_validation(p: Prereg) -> dict[str, Any]:
    return _evaluate_selected(p, "validation", p.splits.validation_start, p.splits.validation_end)


def stage_holdout(p: Prereg, force: bool = False) -> dict[str, Any]:
    marker = RUNS / "holdout_done.json"
    if marker.exists() and not force:
        raise RuntimeError(
            "holdout already evaluated once; rerun requires --force and a decisions.md entry"
        )
    out = _evaluate_selected(p, "holdout", p.splits.holdout_start, p.splits.holdout_end)
    prior = json.loads(marker.read_text())["runs"] if marker.exists() else []
    marker.write_text(
        json.dumps(
            {
                "runs": [
                    *prior,
                    {
                        "time_utc": datetime.now(UTC).isoformat(),
                        "git_sha": _git_sha(),
                        "forced": force,
                    },
                ]
            },
            indent=2,
        )
    )
    return out


def stage_extras(p: Prereg) -> dict[str, Any]:
    """Descriptive full-sample analyses (nothing here feeds selection)."""
    panel = load_panel()
    ctx = Context(p, panel, p.universe.core)
    end = p.splits.holdout_end
    sel = _selected(p)
    out: dict[str, Any] = {}

    # Full-sample paths (regimes U, R, none for benchmarks) + weights + scale
    full: dict[str, dict[str, pd.Series]] = {"U": {}, "R": {}, "none": {}}
    weights, rcs = {}, {}
    for name in sel.values():
        spec = spec_from_name(name)
        for regime in ("U", "R", "none"):
            if regime == "none" and name not in p.grid.benchmarks:
                continue
            res = ctx.run(spec, regime, end)
            full[regime][name] = res.net
            if regime == "U":
                weights[name] = res.weights
                rcs[name] = _avg_risk_contrib(ctx, ctx.targets(spec, "monthly", end))
    for regime, d in full.items():
        _save_returns(f"full_net_{regime}", pd.DataFrame(d))
    for name, w in weights.items():
        w.to_parquet(RUNS / f"weights_{name.replace('|', '_')}.parquet")
    out["risk_contrib_avg"] = rcs

    # Cost multipliers and rebalance-frequency sensitivity (regime U)
    sens: dict[str, dict[str, float]] = {}
    for name in sel.values():
        spec = spec_from_name(name)
        for cm in p.costs_bps_one_way.multipliers:
            res = ctx.run(spec, "U", end, cm)
            s = evaluate(res, ctx, str(res.net.index[0].date()), end)
            sens[f"{name}@cost{cm:g}x"] = s
            _log_trial("sensitivity", spec, regime_cfg(p, "U", cm), "monthly", "core", s)
        freqs: tuple[Rebalance, ...] = ("quarterly", "monthly_band")
        for freq in freqs:
            res = ctx.run(spec, "U", end, 1.0, freq)
            s = evaluate(res, ctx, str(res.net.index[0].date()), end)
            sens[f"{name}@{freq}"] = s
            _log_trial("sensitivity", spec, regime_cfg(p, "U"), freq, "core", s)
    out["sensitivity"] = sens
    out["breakeven_cost_multiplier"] = _breakeven(
        sens, list(sel.values()), p.costs_bps_one_way.multipliers
    )

    # Stress windows on full-sample paths
    stress: dict[str, dict[str, dict[str, dict[str, float]]]] = {}
    for regime in ("U", "none"):
        frame = pd.DataFrame(full[regime])
        for wname, (a, b) in p.stress_windows.items():
            seg = frame.loc[a:b]
            stress.setdefault(regime, {})[wname] = {
                str(c): {
                    "return": float(np.prod(1 + seg[c].to_numpy()) - 1),
                    "max_dd": mt.max_drawdown(seg[c])[0],
                }
                for c in seg.columns
            }
    out["stress"] = stress
    out["synthetic_shocks"] = _synthetic_shocks(weights, list(ctx.returns.columns))
    out["correlation_stress"] = _correlation_stress(ctx, weights, p)

    # Crypto add-on: common window from ETH availability + 252 sessions; core vs core+crypto
    out["crypto"] = _crypto_addon(p, panel, sel)
    _write_json("extras", out)
    return out


def _avg_risk_contrib(ctx: Context, tg: Targets) -> dict[str, float]:
    spec = tg.spec
    cov_method = "sample" if spec.method in ("equal_weight", "sixty_forty") else spec.cov
    acc = np.zeros(len(ctx.returns.columns))
    x = ctx.excess.to_numpy()
    idx = pd.DatetimeIndex(ctx.excess.index)
    for d in tg.weights.index:
        w = tg.weights.loc[d]
        i = int(idx.searchsorted(d)) + 1
        win = (
            252
            if spec.window == "expanding" or spec.method in ("equal_weight", "sixty_forty")
            else int(spec.window)
        )
        lo = 0 if spec.window == "expanding" else max(0, i - win)
        cov = estimate_cov(x[lo:i], cov_method, ctx.p.risk_budget.cov_ewma_lambda)
        rc = risk_contributions(w.to_numpy(), cov)
        acc += rc / rc.sum()
    return dict(zip(ctx.returns.columns, (acc / len(tg.weights)).tolist(), strict=True))


def _breakeven(
    sens: dict[str, dict[str, float]], names: list[str], mults: list[float]
) -> dict[str, float | None]:
    """Cost multiplier where net Sharpe drops to the equal-weight net Sharpe (linear interp)."""
    out: dict[str, float | None] = {}
    for n in names:
        if n == "equal_weight":
            continue
        diffs = [
            sens[f"{n}@cost{m:g}x"]["sharpe"] - sens[f"equal_weight@cost{m:g}x"]["sharpe"]
            for m in mults
        ]
        val: float | None = None
        for (m0, d0), (m1, d1) in zip(
            zip(mults, diffs, strict=True), zip(mults[1:], diffs[1:], strict=True), strict=False
        ):
            if d0 > 0 >= d1:
                val = m0 + (m1 - m0) * d0 / (d0 - d1)
                break
        if val is None and diffs[-1] > 0:
            val = float("inf")
        out[n] = val
    return out


SHOCKS = {
    "equities_-20_bonds_+5": {"eq": -0.20, "bond": 0.05},
    "equities_-20_bonds_-10": {"eq": -0.20, "bond": -0.10},
    "gold_-15": {"gold": -0.15},
    "gold_+15": {"gold": 0.15},
}
GROUPS = {
    "eq": ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ"],
    "bond": ["TLT", "IEF", "SHY", "LQD", "HYG", "TIP"],
    "gold": ["GLD"],
}


def _synthetic_shocks(
    weights: dict[str, pd.DataFrame], assets: list[str]
) -> dict[str, dict[str, float]]:
    """Instant P&L of the latest post-trade weights under stylised shocks (no correlation model)."""
    out: dict[str, dict[str, float]] = {}
    for shock, spec in SHOCKS.items():
        vec = np.zeros(len(assets))
        for grp, move in spec.items():
            for a in GROUPS[grp]:
                vec[assets.index(a)] = move
        out[shock] = {n: float(w.iloc[-1][assets].to_numpy() @ vec) for n, w in weights.items()}
    return out


def _correlation_stress(
    ctx: Context, weights: dict[str, pd.DataFrame], p: Prereg
) -> dict[str, dict[str, float]]:
    """Ex-ante annualised vol of the latest weights under three covariances.

    (a) last 252 sessions, (b) GFC window, (c) correlations pushed halfway to +0.8 (a convex
    combination of PSD matrices stays PSD).
    """
    x = ctx.excess
    normal = x.iloc[-252:].cov().to_numpy()
    a, b = p.stress_windows["gfc"]
    gfc = x.loc[a:b].cov().to_numpy()
    sd = np.sqrt(np.diag(normal))
    corr = normal / np.outer(sd, sd)
    high = 0.8 * np.ones_like(corr)
    np.fill_diagonal(high, 1.0)
    pushed = np.outer(sd, sd) * (0.5 * corr + 0.5 * high)
    out: dict[str, dict[str, float]] = {}
    cols = list(x.columns)
    for n, w in weights.items():
        v = w.iloc[-1][cols].to_numpy()
        out[n] = {
            k: float(np.sqrt(v @ c @ v * mt.PPY))
            for k, c in {"last_252d": normal, "gfc_cov": gfc, "corr_to_0.8_half": pushed}.items()
        }
    return out


def _crypto_addon(p: Prereg, panel: Panel, sel: dict[str, str]) -> dict[str, Any]:
    eth = panel.returns["ETH"].dropna()
    start = str(pd.Timestamp(eth.index[0]).date())
    core = Context(p, panel, p.universe.core, start)
    plus = Context(p, panel, [*p.universe.core, *p.universe.crypto], start)
    end = p.splits.holdout_end
    res: dict[str, Any] = {"window_start_data": start}
    for regime in ("U", "R"):
        rows: dict[str, Any] = {}
        nets = {}
        for name in sel.values():
            if name == "sixty_forty":
                continue
            spec = spec_from_name(name)
            a = core.run(spec, regime, end)
            b = plus.run(spec, regime, end)
            common_start = max(a.net.index[0], b.net.index[0])
            na, nb = a.net.loc[common_start:], b.net.loc[common_start:]
            ma = mt.summary(na, core.rf, core.market)
            mb = mt.summary(nb, plus.rf, plus.market)
            _log_trial("crypto", spec, regime_cfg(p, regime), "monthly", "core+crypto", mb)
            ex_a = (na - core.rf.loc[na.index]).to_numpy()
            ex_b = (nb - plus.rf.loc[nb.index]).to_numpy()
            d, se, pv = inf.lw_sharpe_diff(ex_b, ex_a)
            avg_crypto = float(b.weights[p.universe.crypto].sum(axis=1).mean())
            rows[name] = {
                "core": ma,
                "core_plus_crypto": mb,
                "lw_diff": {"diff": d, "se": se, "p": pv},
                "avg_crypto_weight": avg_crypto,
                "eval_start": str(common_start.date()),
            }
            nets[f"{name}|core"], nets[f"{name}|plus"] = na, nb
        res[regime] = rows
        _save_returns(f"crypto_net_{regime}", pd.DataFrame(nets))
    return res
