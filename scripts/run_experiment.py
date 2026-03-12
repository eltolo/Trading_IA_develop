from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if _SRC.exists():
    sys.path.insert(0, str(_SRC))
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from debate_trading.backtest.config import load_backtest_config_default
from debate_trading.backtest.engine import BacktestEngine, compute_metrics
from debate_trading.utils.technical_engine import fetch_history

from scripts import collect_backtest_metrics as cbm


def _require_str(cfg: dict[str, Any], key: str) -> str:
    val = cfg.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"missing_or_invalid:{key}")
    return val.strip()


def _date_or_none(val: Any) -> str | None:
    if val in {None, "", "null"}:
        return None
    return str(val)


def _slice(prices: pd.DataFrame, start: str | None, end: str | None) -> pd.DataFrame:
    if start:
        prices = prices.loc[prices.index >= start]
    if end:
        prices = prices.loc[prices.index <= end]
    return prices


def _run_one(prices: pd.DataFrame, strategy: str, cfg) -> dict[str, Any]:
    close = prices["Close"].dropna()
    if close.empty:
        return {"strategy": strategy, "error": "no_close_data"}

    signals = cbm.build_signals(strategy, close, prices)
    engine = BacktestEngine(cfg)
    curve = engine.run(prices, signals)
    metrics = compute_metrics(trades=engine.trades, equity_curve=curve)

    exposure_avg = float(curve["exposure_pct"].mean()) if not curve.empty and "exposure_pct" in curve.columns else float("nan")
    exposure_max = float(curve["exposure_pct"].max()) if not curve.empty and "exposure_pct" in curve.columns else float("nan")

    return {
        "strategy": strategy,
        "equity_end": float(curve["equity"].iloc[-1]) if not curve.empty else float("nan"),
        "sharpe": float(metrics.sharpe),
        "max_drawdown_pct": float(metrics.max_drawdown_pct),
        "exposure_avg": exposure_avg,
        "exposure_max": exposure_max,
    }


def _walk_forward_splits(index: pd.DatetimeIndex, train_years: int, test_years: int) -> list[tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp, pd.Timestamp]]:
    start = index.min()
    end = index.max()
    splits = []
    cur = pd.Timestamp(start)
    while True:
        train_end = cur + pd.DateOffset(years=int(train_years))
        test_end = train_end + pd.DateOffset(years=int(test_years))
        if train_end >= end or test_end > end:
            break
        splits.append((cur, train_end, train_end, test_end))
        cur = cur + pd.DateOffset(years=int(test_years))
    return splits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default="reports/experiments")
    args = ap.parse_args()

    cfg_path = Path(str(args.config)).resolve()
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise SystemExit("invalid_config")

    hypothesis = cfg.get("hypothesis") or {}
    hypothesis_id = _require_str(hypothesis, "id")
    _require_str(hypothesis, "statement")
    _require_str(hypothesis, "rationale")

    data = cfg.get("data") or {}
    ticker = _require_str(data, "ticker")
    period = _require_str(data, "period")

    prices = fetch_history(ticker, period)
    if prices.empty or "Close" not in prices.columns:
        raise SystemExit("no_price_data")

    start = _date_or_none(data.get("start"))
    end = _date_or_none(data.get("end"))
    prices = _slice(prices, start, end)
    if prices.empty:
        raise SystemExit("empty_after_slice")

    splits_cfg = cfg.get("splits") or {}
    is_cfg = splits_cfg.get("in_sample") or {}
    os_cfg = splits_cfg.get("out_sample") or {}
    wf_cfg = splits_cfg.get("walk_forward") or {}

    strategies = cfg.get("strategies") or []
    if not strategies:
        raise SystemExit("missing_strategies")

    costs = cfg.get("costs") or {}
    position = cfg.get("position") or {}
    base = load_backtest_config_default(_ROOT)
    base = replace(
        base,
        slippage_bps=float(costs.get("slippage_bps", base.slippage_bps)),
        commission_bps=float(costs.get("commission_bps", base.commission_bps)),
        rollover_bps_per_year=float(costs.get("rollover_bps_per_year", base.rollover_bps_per_year)),
        position_size_pct=float(position.get("position_size_pct", base.position_size_pct)),
    )

    rows: list[dict[str, Any]] = []
    for strategy in strategies:
        cfg_s = cbm.apply_cfg(str(strategy), base)

        is_prices = _slice(prices, _date_or_none(is_cfg.get("start")), _date_or_none(is_cfg.get("end")))
        if not is_prices.empty:
            r = _run_one(is_prices, str(strategy), cfg_s)
            r.update({"split": "in_sample"})
            rows.append(r)

        os_prices = _slice(prices, _date_or_none(os_cfg.get("start")), _date_or_none(os_cfg.get("end")))
        if not os_prices.empty:
            r = _run_one(os_prices, str(strategy), cfg_s)
            r.update({"split": "out_sample"})
            rows.append(r)

        train_years = int(wf_cfg.get("train_years", 3))
        test_years = int(wf_cfg.get("test_years", 1))
        wf_splits = _walk_forward_splits(prices.index, train_years, test_years)
        for j, (_, train_end, test_start, test_end) in enumerate(wf_splits, start=1):
            test_prices = _slice(prices, str(test_start.date()), str(test_end.date()))
            if test_prices.empty:
                continue
            r = _run_one(test_prices, str(strategy), cfg_s)
            r.update({"split": f"walk_forward_{j}", "wf_train_end": str(train_end.date())})
            rows.append(r)

    out_dir = (_ROOT / str(args.out)).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"experiment_{hypothesis_id}_{ts}.csv"
    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False, encoding="utf-8")

    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
