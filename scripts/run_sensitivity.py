from __future__ import annotations

import argparse
import itertools
import sys
from dataclasses import replace
from datetime import datetime, timezone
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

from scripts import run_backtest as rb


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


def _apply_costs(base, costs: dict[str, Any]):
    def _float_or_none(val: Any):
        if val is None:
            return None
        return float(val)

    return replace(
        base,
        slippage_bps=float(costs.get("slippage_bps", base.slippage_bps)),
        commission_bps=float(costs.get("commission_bps", base.commission_bps)),
        commission_buy_pct=_float_or_none(costs.get("commission_buy_pct")),
        market_fee_buy_pct=_float_or_none(costs.get("market_fee_buy_pct")),
        commission_sell_pct=_float_or_none(costs.get("commission_sell_pct")),
        market_fee_sell_pct=_float_or_none(costs.get("market_fee_sell_pct")),
        rollover_bps_per_year=float(costs.get("rollover_bps_per_year", base.rollover_bps_per_year)),
    )


def _signals(strategy: str, prices: pd.DataFrame, params: dict[str, Any]) -> pd.Series:
    close = prices["Close"].astype(float)
    if strategy == "vol_compression_breakout":
        return rb.build_vol_compression_breakout_signals(
            close,
            low_rank=float(params["low_rank"]),
            high_rank=float(params["high_rank"]),
            breakout_window=int(params["breakout_window"]),
        )
    if strategy == "vol_breakout_volume":
        return rb.build_vol_breakout_volume_signals(
            prices,
            low_rank=float(params["low_rank"]),
            high_rank=float(params["high_rank"]),
            breakout_window=int(params["breakout_window"]),
            vol_z=float(params["vol_z"]),
        )
    raise ValueError(f"unknown_strategy:{strategy}")


def _run_portfolio(prices_by_ticker: dict[str, pd.DataFrame], strategy: str, params: dict[str, Any], cfg) -> dict[str, Any]:
    if not prices_by_ticker:
        return {"error": "no_price_data"}

    tickers = list(prices_by_ticker.keys())
    per_cap = float(cfg.initial_capital) / float(len(tickers))

    curves = []
    trades = []
    for ticker, prices in prices_by_ticker.items():
        close = prices["Close"].dropna()
        if close.empty:
            continue
        cfg_t = replace(cfg, initial_capital=per_cap)
        signals = _signals(strategy, prices, params)
        engine = BacktestEngine(cfg_t)
        curve = engine.run(prices, signals)
        if curve.empty:
            continue
        curve = curve[["equity", "notional"]].copy()
        curve.columns = [f"equity_{ticker}", f"notional_{ticker}"]
        curves.append(curve)
        trades.extend(engine.trades)

    if not curves:
        return {"error": "no_trades"}

    merged = pd.concat(curves, axis=1).sort_index()
    equity_cols = [c for c in merged.columns if c.startswith("equity_")]
    notional_cols = [c for c in merged.columns if c.startswith("notional_")]
    merged[equity_cols] = merged[equity_cols].ffill()
    merged[notional_cols] = merged[notional_cols].ffill()
    merged["equity"] = merged[equity_cols].sum(axis=1)
    merged["notional"] = merged[notional_cols].sum(axis=1)
    merged["exposure_pct"] = merged["notional"] / merged["equity"].replace(0, pd.NA)
    merged["equity_return_1d"] = merged["equity"].pct_change().astype(float)

    metrics = compute_metrics(trades=trades, equity_curve=merged)
    exposure_avg = float(merged["exposure_pct"].mean())
    exposure_max = float(merged["exposure_pct"].max())

    return {
        "equity_end": float(merged["equity"].iloc[-1]),
        "total_trades": int(metrics.total_trades),
        "sharpe": float(metrics.sharpe),
        "max_drawdown_pct": float(metrics.max_drawdown_pct),
        "exposure_avg": exposure_avg,
        "exposure_max": exposure_max,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default="reports/experiments")
    ap.add_argument("--hypothesis", default="")
    ap.add_argument("--tickers", default="")
    args = ap.parse_args()

    cfg_path = Path(str(args.config)).resolve()
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise SystemExit("invalid_config")

    hypotheses = cfg.get("hypotheses") or []
    if not hypotheses:
        raise SystemExit("missing_hypotheses")

    base = load_backtest_config_default(_ROOT)
    rows: list[dict[str, Any]] = []

    for h in hypotheses:
        if args.hypothesis and str(h.get("id")) != str(args.hypothesis):
            continue
        hid = str(h.get("id") or "").strip()
        strategy = str(h.get("strategy") or "").strip()
        tickers = h.get("tickers") or []
        if args.tickers:
            tickers = [t.strip() for t in str(args.tickers).split(",") if t.strip()]
        if not hid or not strategy or not tickers:
            raise SystemExit("missing_required_fields")

        params = h.get("params") or {}
        keys = list(params.keys())
        values = [params[k] for k in keys]

        costs = h.get("costs") or {}
        cfg_cost = _apply_costs(base, costs)
        splits_cfg = h.get("splits") or {}
        is_cfg = splits_cfg.get("in_sample") or {}
        os_cfg = splits_cfg.get("out_sample") or {}

        prices_by_ticker = {}
        for ticker in tickers:
            prices = fetch_history(str(ticker), "max")
            if prices.empty or "Close" not in prices.columns:
                continue
            prices_by_ticker[str(ticker)] = prices.sort_index()

        for combo in itertools.product(*values):
            p = {k: v for k, v in zip(keys, combo)}

            is_prices_by = {
                t: _slice(p_df, _date_or_none(is_cfg.get("start")), _date_or_none(is_cfg.get("end")))
                for t, p_df in prices_by_ticker.items()
            }
            if any(not p_df.empty for p_df in is_prices_by.values()):
                r = _run_portfolio(is_prices_by, strategy, p, cfg_cost)
                r.update({"hypothesis": hid, "split": "in_sample", **p})
                rows.append(r)

            os_prices_by = {
                t: _slice(p_df, _date_or_none(os_cfg.get("start")), _date_or_none(os_cfg.get("end")))
                for t, p_df in prices_by_ticker.items()
            }
            if any(not p_df.empty for p_df in os_prices_by.values()):
                r = _run_portfolio(os_prices_by, strategy, p, cfg_cost)
                r.update({"hypothesis": hid, "split": "out_sample", **p})
                rows.append(r)

    out_dir = (_ROOT / str(args.out)).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"sensitivity_{ts}.csv"
    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False, encoding="utf-8")
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
