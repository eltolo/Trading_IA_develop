from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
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


def _walk_forward_splits(
    index: pd.DatetimeIndex,
    train_years: int,
    test_years: int,
    *,
    start: str | None = None,
    end: str | None = None,
) -> list[tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp, pd.Timestamp]]:
    start_ts = pd.Timestamp(start) if start else index.min()
    end_ts = pd.Timestamp(end) if end else index.max()
    splits = []
    cur = pd.Timestamp(start_ts)
    while True:
        train_end = cur + pd.DateOffset(years=int(train_years))
        test_end = train_end + pd.DateOffset(years=int(test_years))
        if train_end >= end_ts or test_end > end_ts:
            break
        splits.append((cur, train_end, train_end, test_end))
        cur = cur + pd.DateOffset(years=int(test_years))
    return splits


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
        "total_trades": int(metrics.total_trades),
        "profit_factor": float(metrics.profit_factor),
        "expectancy": float(metrics.expectancy),
        "sharpe": float(metrics.sharpe),
        "max_drawdown_pct": float(metrics.max_drawdown_pct),
        "exposure_avg": exposure_avg,
        "exposure_max": exposure_max,
    }


def _run_portfolio(
    prices_by_ticker: dict[str, pd.DataFrame],
    strategy: str,
    cfg,
    *,
    risk_on_only: bool = False,
) -> dict[str, Any]:
    if not prices_by_ticker:
        return {"strategy": strategy, "error": "no_price_data"}

    tickers = list(prices_by_ticker.keys())
    per_cap = float(cfg.initial_capital) / float(len(tickers))

    combined_index = pd.DatetimeIndex(sorted(set().union(*(p.index for p in prices_by_ticker.values()))))
    regime_labels = _regime_labels(prices_by_ticker, combined_index) if risk_on_only else None

    curves = []
    trades = []
    for ticker, prices in prices_by_ticker.items():
        close = prices["Close"].dropna()
        if close.empty:
            continue

        cfg_t = replace(cfg, initial_capital=per_cap)
        signals = cbm.build_signals(strategy, close, prices)
        if regime_labels is not None:
            labels = regime_labels.reindex(signals.index)
            signals = signals.where(labels == "risk_on", "HOLD")
        engine = BacktestEngine(cfg_t)
        curve = engine.run(prices, signals)
        if curve.empty:
            continue

        curve = curve[["equity", "notional"]].copy()
        curve.columns = [f"equity_{ticker}", f"notional_{ticker}"]
        curves.append(curve)
        trades.extend(engine.trades)

    if not curves:
        return {"strategy": strategy, "error": "no_trades"}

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
        "strategy": strategy,
        "equity_end": float(merged["equity"].iloc[-1]),
        "total_trades": int(metrics.total_trades),
        "profit_factor": float(metrics.profit_factor),
        "expectancy": float(metrics.expectancy),
        "sharpe": float(metrics.sharpe),
        "max_drawdown_pct": float(metrics.max_drawdown_pct),
        "exposure_avg": exposure_avg,
        "exposure_max": exposure_max,
        "_curve": merged,
        "_trades": trades,
    }


def _randomize_signals(sig: pd.Series, *, seed: int) -> pd.Series:
    rng = np.random.default_rng(int(seed))
    values = sig.values.copy()
    rng.shuffle(values)
    return pd.Series(values, index=sig.index, dtype=str)


def _run_portfolio_random(
    prices_by_ticker: dict[str, pd.DataFrame],
    strategy: str,
    cfg,
    *,
    seed: int,
    risk_on_only: bool = False,
) -> dict[str, Any]:
    if not prices_by_ticker:
        return {"error": "no_price_data"}

    tickers = list(prices_by_ticker.keys())
    per_cap = float(cfg.initial_capital) / float(len(tickers))

    combined_index = pd.DatetimeIndex(sorted(set().union(*(p.index for p in prices_by_ticker.values()))))
    regime_labels = _regime_labels(prices_by_ticker, combined_index) if risk_on_only else None

    curves = []
    trades = []
    for ticker, prices in prices_by_ticker.items():
        close = prices["Close"].dropna()
        if close.empty:
            continue

        cfg_t = replace(cfg, initial_capital=per_cap)
        signals = cbm.build_signals(strategy, close, prices)
        if regime_labels is not None:
            labels = regime_labels.reindex(signals.index)
            signals = signals.where(labels == "risk_on", "HOLD")

        signals = _randomize_signals(signals, seed=seed)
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
        "profit_factor": float(metrics.profit_factor),
        "expectancy": float(metrics.expectancy),
        "sharpe": float(metrics.sharpe),
        "max_drawdown_pct": float(metrics.max_drawdown_pct),
        "exposure_avg": exposure_avg,
        "exposure_max": exposure_max,
    }


def _regime_labels(prices_by_ticker: dict[str, pd.DataFrame], index: pd.DatetimeIndex) -> pd.Series:
    if not prices_by_ticker:
        return pd.Series(index=index, dtype=str)

    trend_flags = []
    for prices in prices_by_ticker.values():
        close = prices["Close"].astype(float)
        sma200 = close.rolling(window=200, min_periods=200).mean()
        trend = (close > sma200).reindex(index)
        trend_flags.append(trend)

    if not trend_flags:
        return pd.Series(index=index, dtype=str)

    trend_df = pd.concat(trend_flags, axis=1)
    frac_up = trend_df.mean(axis=1, skipna=True)

    labels = pd.Series(index=index, dtype=str)
    labels[frac_up >= 0.6] = "risk_on"
    labels[frac_up <= 0.4] = "risk_off"
    labels[(frac_up > 0.4) & (frac_up < 0.6)] = "neutral"
    return labels


def _regime_summary(
    *,
    hypothesis: str,
    split: str,
    prices_by_ticker: dict[str, pd.DataFrame],
    curve: pd.DataFrame,
    trades: list,
) -> list[dict[str, Any]]:
    if curve.empty:
        return []

    labels = _regime_labels(prices_by_ticker, curve.index)
    rows: list[dict[str, Any]] = []
    random_rows: list[dict[str, Any]] = []
    random_rows: list[dict[str, Any]] = []
    for regime in ["risk_on", "neutral", "risk_off"]:
        mask = labels == regime
        if not mask.any():
            continue
        sub = curve.loc[mask].copy()
        sub["equity_return_1d"] = sub["equity"].pct_change().astype(float)

        trades_r = [t for t in trades if pd.Timestamp(t.exit_time) in sub.index]
        metrics = compute_metrics(trades=trades_r, equity_curve=sub)

        rows.append(
            {
                "hypothesis": hypothesis,
                "split": split,
                "regime": regime,
                "n_days": int(mask.sum()),
                "equity_end": float(sub["equity"].iloc[-1]),
                "total_trades": int(metrics.total_trades),
                "profit_factor": float(metrics.profit_factor),
                "sharpe": float(metrics.sharpe),
                "max_drawdown_pct": float(metrics.max_drawdown_pct),
                "exposure_avg": float(sub["exposure_pct"].mean()),
                "exposure_max": float(sub["exposure_pct"].max()),
            }
        )
    return rows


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default="reports/experiments")
    ap.add_argument("--random-seeds", type=int, default=0)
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
    regime_rows: list[dict[str, Any]] = []
    random_rows: list[dict[str, Any]] = []
    for h in hypotheses:
        if bool(h.get("active", True)) is False:
            continue
        hid = str(h.get("id") or "").strip()
        if not hid:
            raise SystemExit("missing_hypothesis_id")

        tickers = h.get("tickers") or []
        strategies = h.get("strategies") or []
        if not tickers or not strategies:
            raise SystemExit(f"missing_tickers_or_strategies:{hid}")

        costs = h.get("costs") or {}
        cfg_cost = _apply_costs(base, costs)
        splits_cfg = h.get("splits") or {}
        is_cfg = splits_cfg.get("in_sample") or {}
        os_cfg = splits_cfg.get("out_sample") or {}
        wf_cfg = splits_cfg.get("walk_forward") or {}
        overall_start = _date_or_none(is_cfg.get("start"))
        overall_end = _date_or_none(os_cfg.get("end"))

        prices_by_ticker: dict[str, pd.DataFrame] = {}
        for ticker in tickers:
            prices = fetch_history(str(ticker), "max")
            if prices.empty or "Close" not in prices.columns:
                continue
            prices_by_ticker[str(ticker)] = prices.sort_index()

        if not prices_by_ticker:
            rows.append({"hypothesis": hid, "ticker": "ALL", "error": "no_price_data"})
            continue

        for strategy in strategies:
            cfg_s = cbm.apply_cfg(str(strategy), cfg_cost)
            risk_on_only = str(strategy) == "byma_combo_loose"

            is_prices_by = {
                t: _slice(p, _date_or_none(is_cfg.get("start")), _date_or_none(is_cfg.get("end")))
                for t, p in prices_by_ticker.items()
            }
            if any(not p.empty for p in is_prices_by.values()):
                r = _run_portfolio(is_prices_by, str(strategy), cfg_s, risk_on_only=risk_on_only)
                curve = r.pop("_curve", pd.DataFrame())
                trades = r.pop("_trades", [])
                r.update({"hypothesis": hid, "ticker": "ALL", "split": "in_sample"})
                rows.append(r)
                regime_rows.extend(
                    _regime_summary(
                        hypothesis=hid,
                        split="in_sample",
                        prices_by_ticker=is_prices_by,
                        curve=curve,
                        trades=trades,
                    )
                )

            os_prices_by = {
                t: _slice(p, _date_or_none(os_cfg.get("start")), _date_or_none(os_cfg.get("end")))
                for t, p in prices_by_ticker.items()
            }
            if any(not p.empty for p in os_prices_by.values()):
                r = _run_portfolio(os_prices_by, str(strategy), cfg_s, risk_on_only=risk_on_only)
                curve = r.pop("_curve", pd.DataFrame())
                trades = r.pop("_trades", [])
                r.update({"hypothesis": hid, "ticker": "ALL", "split": "out_sample"})
                rows.append(r)
                regime_rows.extend(
                    _regime_summary(
                        hypothesis=hid,
                        split="out_sample",
                        prices_by_ticker=os_prices_by,
                        curve=curve,
                        trades=trades,
                    )
                )

            train_years = int(wf_cfg.get("train_years", 3))
            test_years = int(wf_cfg.get("test_years", 1))
            wf_start = _date_or_none(is_cfg.get("start"))
            wf_end = _date_or_none(os_cfg.get("end"))

            combined_index = pd.DatetimeIndex(sorted(set().union(*(p.index for p in prices_by_ticker.values()))))
            wf_splits = _walk_forward_splits(combined_index, train_years, test_years, start=wf_start, end=wf_end)
            for j, (_, train_end, test_start, test_end) in enumerate(wf_splits, start=1):
                test_prices_by = {
                    t: _slice(p, str(test_start.date()), str(test_end.date()))
                    for t, p in prices_by_ticker.items()
                }
                if not any(not p.empty for p in test_prices_by.values()):
                    continue
                r = _run_portfolio(test_prices_by, str(strategy), cfg_s, risk_on_only=risk_on_only)
                curve = r.pop("_curve", pd.DataFrame())
                trades = r.pop("_trades", [])
                split_name = f"walk_forward_{j}"
                r.update({"hypothesis": hid, "ticker": "ALL", "split": split_name, "wf_train_end": str(train_end.date())})
                rows.append(r)
                regime_rows.extend(
                    _regime_summary(
                        hypothesis=hid,
                        split=split_name,
                        prices_by_ticker=test_prices_by,
                        curve=curve,
                        trades=trades,
                    )
                )

            if int(args.random_seeds) > 0:
                for split_name, prices_by in {
                    "out_sample": os_prices_by,
                }.items():
                    if not any(not p.empty for p in prices_by.values()):
                        continue
                    for seed in range(1, int(args.random_seeds) + 1):
                        rr = _run_portfolio_random(prices_by, str(strategy), cfg_s, seed=seed, risk_on_only=risk_on_only)
                        rr.update({"hypothesis": hid, "ticker": "ALL", "split": split_name, "seed": seed})
                        random_rows.append(rr)

    out_dir = (_ROOT / str(args.out)).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"hypotheses_{ts}.csv"
    regime_path = out_dir / f"hypotheses_{ts}_regime.csv"
    random_path = out_dir / f"hypotheses_{ts}_random.csv"
    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False, encoding="utf-8")
    if regime_rows:
        pd.DataFrame(regime_rows).to_csv(regime_path, index=False, encoding="utf-8")
    if random_rows:
        pd.DataFrame(random_rows).to_csv(random_path, index=False, encoding="utf-8")

    print(str(out_path))
    if regime_rows:
        print(str(regime_path))
    if random_rows:
        print(str(random_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
