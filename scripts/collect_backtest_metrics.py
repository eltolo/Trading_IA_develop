from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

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


STRATEGIES = [
    "breakout",
    "trend",
    "trend_vol",
    "trend_rsi",
    "sma_cross",
    "trend_filter",
    "trend_mom",
    "trend_mom_6_1",
    "trend_mom_12_3",
    "trend_mom_vol_25",
    "trend_mom_vol_30",
    "trend_mom_atr",
    "trend_mom_voltarget",
    "trend_mom_atr_voltarget",
    "random_trail",
    "dual_mom",
    "regime_cash",
    "dual_mom_1pct",
    "dual_mom_3pct",
    "dual_mom_voltarget",
    "dual_mom_adapt",
    "dual_mom_adapt_z1",
    "dual_mom_atr",
    "dual_mom_atr_voltarget",
    "dual_mom_voltarget_aggr",
    "dual_mom_5pct",
    "dual_mom_voltarget_boost50",
    "dual_mom_voltarget_boost70",
    "dual_mom_voltarget_boost100",
    "dual_mom_voltarget_boost150",
    "dual_mom_voltarget_boost200",
    "dual_mom_slow150",
    "dual_mom_slow250",
    "dual_mom_voltarget_boost100_slow150",
    "dual_mom_voltarget_boost100_slow250",
    "dual_mom_slope",
    "dual_mom_slope_voltarget",
    "dual_mom_volspike",
    "dual_mom_volspike_voltarget",
    "dual_mom_dd8",
    "dual_mom_dd10",
    "range_meanrev",
    "range_meanrev_tight",
    "vol_compression_breakout",
    "vol_compression_breakout_loose",
    "cost_aware_mom",
    "vol_breakout_volume",
    "vol_breakout_volume_loose",
    "byma_combo_loose",
]


def build_signals(strategy: str, close: pd.Series, prices: pd.DataFrame) -> pd.Series:
    if strategy == "trend":
        return rb.build_trend_breakout_signals(close)
    if strategy == "trend_vol":
        return rb.build_trend_vol_signals(close)
    if strategy == "trend_rsi":
        return rb.build_trend_rsi_signals(close)
    if strategy == "sma_cross":
        return rb.build_sma_crossover_signals(close)
    if strategy == "trend_filter":
        return rb.build_trend_filter_signals(close)
    if strategy == "trend_mom":
        return rb.build_trend_momentum_signals(close)
    if strategy == "trend_mom_6_1":
        return rb.build_trend_momentum_signals(close, mom_long=126, mom_short=21)
    if strategy == "trend_mom_12_3":
        return rb.build_trend_momentum_signals(close, mom_long=252, mom_short=63)
    if strategy == "trend_mom_vol_25":
        return rb.build_trend_momentum_vol_signals(close, vol_target=0.25)
    if strategy == "trend_mom_vol_30":
        return rb.build_trend_momentum_vol_signals(close, vol_target=0.30)
    if strategy in {"trend_mom_atr", "trend_mom_voltarget", "trend_mom_atr_voltarget"}:
        return rb.build_trend_momentum_signals(close)
    if strategy == "random_trail":
        rng = rb.np.random.default_rng(42)
        sig = pd.Series("HOLD", index=close.index, dtype=str)
        for i in range(0, len(sig), 20):
            if rng.random() < 0.5:
                sig.iloc[i] = "BUY"
        return sig
    if strategy == "dual_mom":
        return rb.build_dual_momentum_signals(close)
    if strategy == "regime_cash":
        return rb.build_regime_cash_signals(close)
    if strategy == "dual_mom_1pct":
        return rb.build_dual_momentum_signals(close, mom_threshold=0.01)
    if strategy == "dual_mom_3pct":
        return rb.build_dual_momentum_signals(close, mom_threshold=0.03)
    if strategy == "dual_mom_5pct":
        return rb.build_dual_momentum_signals(close, mom_threshold=0.05)
    if strategy == "dual_mom_slow150":
        return rb.build_dual_momentum_signals(close, slow=150)
    if strategy == "dual_mom_slow250":
        return rb.build_dual_momentum_signals(close, slow=250)
    if strategy == "dual_mom_voltarget_boost100_slow150":
        return rb.build_dual_momentum_signals(close, slow=150)
    if strategy == "dual_mom_voltarget_boost100_slow250":
        return rb.build_dual_momentum_signals(close, slow=250)
    if strategy == "dual_mom_slope":
        return rb.build_dual_momentum_slope_signals(close)
    if strategy == "dual_mom_slope_voltarget":
        return rb.build_dual_momentum_slope_signals(close)
    if strategy == "dual_mom_volspike":
        return rb.build_dual_momentum_vol_spike_signals(close)
    if strategy == "dual_mom_volspike_voltarget":
        return rb.build_dual_momentum_vol_spike_signals(close)
    if strategy == "dual_mom_dd8":
        return rb.build_dual_momentum_dd_guard_signals(close, dd_max=0.08)
    if strategy == "dual_mom_dd10":
        return rb.build_dual_momentum_dd_guard_signals(close, dd_max=0.10)
    if strategy == "range_meanrev":
        return rb.build_range_meanrev_signals(close, window=20, z_entry=1.0, z_exit=0.0)
    if strategy == "range_meanrev_tight":
        return rb.build_range_meanrev_signals(close, window=20, z_entry=0.7, z_exit=0.0)
    if strategy == "vol_compression_breakout":
        return rb.build_vol_compression_breakout_signals(close)
    if strategy == "vol_compression_breakout_loose":
        return rb.build_vol_compression_breakout_loose_signals(close)
    if strategy == "cost_aware_mom":
        return rb.build_cost_aware_momentum_signals(prices)
    if strategy == "vol_breakout_volume":
        return rb.build_vol_breakout_volume_signals(prices)
    if strategy == "vol_breakout_volume_loose":
        return rb.build_vol_breakout_volume_loose_signals(prices)
    if strategy == "byma_combo_loose":
        return rb.build_byma_combo_loose_signals(prices)
    if strategy in {
        "dual_mom_voltarget",
        "dual_mom_atr",
        "dual_mom_atr_voltarget",
        "dual_mom_voltarget_aggr",
        "dual_mom_voltarget_boost50",
        "dual_mom_voltarget_boost70",
        "dual_mom_voltarget_boost100",
        "dual_mom_voltarget_boost150",
        "dual_mom_voltarget_boost200",
    }:
        return rb.build_dual_momentum_signals(close)
    if strategy == "dual_mom_adapt":
        return rb.build_dual_momentum_adapt_signals(close)
    if strategy == "dual_mom_adapt_z1":
        return rb.build_dual_momentum_adapt_signals(close, z_threshold=1.0)
    return rb.build_breakout_signals(close)


def apply_cfg(strategy: str, cfg):
    if strategy in {
        "trend_vol",
        "trend_rsi",
        "sma_cross",
        "trend_filter",
        "trend_mom",
        "trend_mom_6_1",
        "trend_mom_12_3",
        "trend_mom_vol_25",
        "trend_mom_vol_30",
        "trend_mom_atr",
        "trend_mom_voltarget",
        "trend_mom_atr_voltarget",
        "random_trail",
        "dual_mom",
        "regime_cash",
        "dual_mom_1pct",
        "dual_mom_3pct",
        "dual_mom_5pct",
        "dual_mom_voltarget",
        "dual_mom_adapt",
        "dual_mom_adapt_z1",
        "dual_mom_atr",
        "dual_mom_atr_voltarget",
        "dual_mom_voltarget_aggr",
        "dual_mom_voltarget_boost50",
        "dual_mom_voltarget_boost70",
        "dual_mom_voltarget_boost100",
        "dual_mom_voltarget_boost150",
        "dual_mom_voltarget_boost200",
        "dual_mom_slow150",
        "dual_mom_slow250",
        "dual_mom_voltarget_boost100_slow150",
        "dual_mom_voltarget_boost100_slow250",
        "dual_mom_slope",
        "dual_mom_slope_voltarget",
        "dual_mom_volspike",
        "dual_mom_volspike_voltarget",
        "dual_mom_dd8",
        "dual_mom_dd10",
        "range_meanrev",
        "range_meanrev_tight",
        "vol_compression_breakout",
        "vol_compression_breakout_loose",
        "cost_aware_mom",
        "vol_breakout_volume",
        "vol_breakout_volume_loose",
        "byma_combo_loose",
    }:
        cfg = replace(cfg, allow_short=False)

    if strategy in {"trend_mom_atr", "trend_mom_atr_voltarget", "random_trail", "dual_mom_atr", "dual_mom_atr_voltarget"}:
        cfg = replace(cfg, use_atr_stop=True, atr_window=14, atr_mult=3.0)

    if strategy in {
        "trend_mom_voltarget",
        "trend_mom_atr_voltarget",
        "dual_mom_voltarget",
        "dual_mom_atr_voltarget",
        "dual_mom_slope_voltarget",
        "dual_mom_volspike_voltarget",
        "byma_combo_loose",
    }:
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.25,
            vol_window=20,
            min_position_size_pct=2.0,
            max_position_size_pct=15.0,
        )

    if strategy == "dual_mom_voltarget_aggr":
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.30,
            vol_window=20,
            min_position_size_pct=5.0,
            max_position_size_pct=30.0,
        )

    if strategy == "dual_mom_voltarget_boost50":
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.35,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=50.0,
        )

    if strategy == "dual_mom_voltarget_boost70":
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.40,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=70.0,
        )

    if strategy == "dual_mom_voltarget_boost100":
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.50,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=100.0,
        )

    if strategy in {"dual_mom_voltarget_boost100_slow150", "dual_mom_voltarget_boost100_slow250"}:
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.50,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=100.0,
        )

    if strategy == "dual_mom_voltarget_boost150":
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.55,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=150.0,
        )

    if strategy == "dual_mom_voltarget_boost200":
        cfg = replace(
            cfg,
            use_vol_target=True,
            target_vol_annual=0.65,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=200.0,
        )

    if strategy == "random_trail":
        cfg = replace(cfg, use_trailing_stop=True, trailing_stop_pct=0.05)

    return cfg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", default="SPY")
    ap.add_argument("--period", default="5y")
    ap.add_argument("--out", default="reports/backtest_metrics.csv")
    args = ap.parse_args()

    cfg_base = load_backtest_config_default(_ROOT)
    prices = fetch_history(args.ticker, args.period)
    if prices.empty or "Close" not in prices.columns:
        raise SystemExit("no_price_data")

    close = prices["Close"].dropna()
    if close.empty:
        raise SystemExit("no_close_data")

    rows = []
    for strategy in STRATEGIES:
        cfg = apply_cfg(strategy, cfg_base)
        signals = build_signals(strategy, close, prices)
        engine = BacktestEngine(cfg)
        curve = engine.run(prices, signals)
        metrics = compute_metrics(trades=engine.trades, equity_curve=curve)

        exposure_avg = float(curve["exposure_pct"].mean()) if not curve.empty and "exposure_pct" in curve.columns else float("nan")
        exposure_max = float(curve["exposure_pct"].max()) if not curve.empty and "exposure_pct" in curve.columns else float("nan")
        equity_end = float(curve["equity"].iloc[-1]) if not curve.empty else float("nan")

        rows.append(
            {
                "strategy": strategy,
                "equity_end": equity_end,
                "sharpe": float(metrics.sharpe),
                "max_drawdown_pct": float(metrics.max_drawdown_pct),
                "exposure_avg": exposure_avg,
                "exposure_max": exposure_max,
            }
        )

    out_path = (_ROOT / args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False, encoding="utf-8")

    print(str(out_path))
    print(
        df.to_markdown(
            index=False,
            floatfmt=".3f",
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
