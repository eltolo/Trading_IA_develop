from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import replace
import numpy as np

import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if _SRC.exists():
    sys.path.insert(0, str(_SRC))

from debate_trading.backtest.config import load_backtest_config
from debate_trading.backtest.engine import BacktestEngine, compute_metrics
from debate_trading.utils.technical_engine import fetch_history


DEFAULT_TICKERS = [
    "GGAL.BA",
    "YPFD.BA",
    "PAMP.BA",
    "SPY",
    "QQQ",
    "AAPL",
    "MSFT",
    "IBIT",
]


def build_breakout_signals(close: pd.Series) -> pd.Series:
    c = close.astype(float)
    sma20 = c.rolling(window=20, min_periods=20).mean()
    sma60 = c.rolling(window=60, min_periods=60).mean()

    delta = c.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    avg_loss = loss.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    rsi14 = 100 - (100 / (1 + rs))

    hh20_prev = c.rolling(window=20, min_periods=20).max().shift(1)
    ll20_prev = c.rolling(window=20, min_periods=20).min().shift(1)

    regime_up = sma20 > sma60
    regime_dn = sma20 < sma60
    mom_up = rsi14 > 55.0
    mom_dn = rsi14 < 45.0
    breakout_up = c > hh20_prev
    breakout_dn = c < ll20_prev

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[(regime_up & mom_up & breakout_up).fillna(False)] = "BUY"
    sig[(regime_dn & mom_dn & breakout_dn).fillna(False)] = "SELL"
    return sig


def build_trend_vol_signals(close: pd.Series, vol_window: int = 20, vol_target: float = 0.25) -> pd.Series:
    c = close.astype(float)
    sma200 = c.rolling(window=200, min_periods=200).mean()
    ret = c.pct_change()
    vol = ret.rolling(window=vol_window, min_periods=vol_window).std() * np.sqrt(252.0)

    trend_up = c > sma200
    vol_ok = vol < float(vol_target)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[(trend_up & vol_ok).fillna(False)] = "BUY"
    sig[((~trend_up) | (~vol_ok)).fillna(False)] = "SELL"
    return sig


def build_trend_rsi_signals(close: pd.Series, rsi_window: int = 14) -> pd.Series:
    c = close.astype(float)
    sma200 = c.rolling(window=200, min_periods=200).mean()

    delta = c.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / float(rsi_window), adjust=False, min_periods=rsi_window).mean()
    avg_loss = loss.ewm(alpha=1 / float(rsi_window), adjust=False, min_periods=rsi_window).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))

    trend_up = c > sma200
    buy = trend_up & (rsi > 50.0) & (rsi < 70.0)
    exit_cond = (~trend_up) | (rsi < 45.0)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[exit_cond.fillna(False)] = "SELL"
    return sig


def build_sma_crossover_signals(close: pd.Series, fast: int = 50, slow: int = 200) -> pd.Series:
    c = close.astype(float)
    sma_fast = c.rolling(window=fast, min_periods=fast).mean()
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    buy = sma_fast > sma_slow
    sell = sma_fast < sma_slow

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_trend_filter_signals(close: pd.Series, slow: int = 200) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    buy = c > sma_slow
    sell = c < sma_slow

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_trend_momentum_signals(close: pd.Series, slow: int = 200) -> pd.Series:
    return build_trend_momentum_param_signals(
        close,
        slow=slow,
        mom_long=252,
        mom_short=21,
        mom_threshold=0.0,
    )


def build_trend_momentum_param_signals(
    close: pd.Series,
    slow: int = 200,
    mom_long: int = 252,
    mom_short: int = 21,
    mom_threshold: float = 0.0,
) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom_long_ret = c / c.shift(int(mom_long)) - 1.0
    mom_short_ret = c / c.shift(int(mom_short)) - 1.0
    mom = mom_long_ret - mom_short_ret

    buy = (c > sma_slow) & (mom > float(mom_threshold))
    sell = (c < sma_slow) | (mom < float(mom_threshold))

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_trend_momentum_vol_signals(
    close: pd.Series,
    slow: int = 200,
    mom_long: int = 252,
    mom_short: int = 21,
    mom_threshold: float = 0.0,
    vol_window: int = 20,
    vol_target: float = 0.25,
) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom_long_ret = c / c.shift(int(mom_long)) - 1.0
    mom_short_ret = c / c.shift(int(mom_short)) - 1.0
    mom = mom_long_ret - mom_short_ret

    ret = c.pct_change()
    vol = ret.rolling(window=vol_window, min_periods=vol_window).std() * np.sqrt(252.0)
    vol_ok = vol < float(vol_target)

    buy = (c > sma_slow) & (mom > float(mom_threshold)) & vol_ok
    sell = (c < sma_slow) | (mom < float(mom_threshold)) | (~vol_ok)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_dual_momentum_signals(close: pd.Series, slow: int = 200, mom_threshold: float = 0.02) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom_12m = c / c.shift(252) - 1.0
    mom_1m = c / c.shift(21) - 1.0
    mom = mom_12m - mom_1m

    buy = (c > sma_slow) & (mom > float(mom_threshold))
    sell = (c < sma_slow) | (mom < 0.0)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_dual_momentum_adapt_signals(
    close: pd.Series,
    slow: int = 200,
    mom_window: int = 252,
    z_window: int = 252,
    z_threshold: float = 0.0,
) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom = c / c.shift(int(mom_window)) - 1.0
    mom_mean = mom.rolling(window=int(z_window), min_periods=int(z_window)).mean()
    mom_std = mom.rolling(window=int(z_window), min_periods=int(z_window)).std()
    z = (mom - mom_mean) / mom_std.replace(0, pd.NA)

    buy = (c > sma_slow) & (z > float(z_threshold))
    sell = (c < sma_slow) | (z < 0.0)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_dual_momentum_slope_signals(
    close: pd.Series,
    slow: int = 200,
    mom_threshold: float = 0.02,
    slope_window: int = 20,
) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()
    sma_slow_prev = sma_slow.shift(int(slope_window))

    mom_12m = c / c.shift(252) - 1.0
    mom_1m = c / c.shift(21) - 1.0
    mom = mom_12m - mom_1m

    slope_up = sma_slow > sma_slow_prev
    buy = (c > sma_slow) & slope_up & (mom > float(mom_threshold))
    sell = (c < sma_slow) | (mom < 0.0) | (~slope_up)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_dual_momentum_vol_spike_signals(
    close: pd.Series,
    slow: int = 200,
    mom_threshold: float = 0.02,
    vol_window: int = 20,
    spike_window: int = 252,
    spike_quantile: float = 0.9,
) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom_12m = c / c.shift(252) - 1.0
    mom_1m = c / c.shift(21) - 1.0
    mom = mom_12m - mom_1m

    vol = c.pct_change().rolling(window=vol_window, min_periods=vol_window).std() * np.sqrt(252.0)
    vol_spike = vol.rolling(window=spike_window, min_periods=spike_window).quantile(spike_quantile)

    buy = (c > sma_slow) & (mom > float(mom_threshold)) & (vol < vol_spike)
    sell = (c < sma_slow) | (mom < 0.0) | (vol > vol_spike)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_dual_momentum_dd_guard_signals(
    close: pd.Series,
    slow: int = 200,
    mom_threshold: float = 0.02,
    dd_window: int = 252,
    dd_max: float = 0.08,
) -> pd.Series:
    c = close.astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom_12m = c / c.shift(252) - 1.0
    mom_1m = c / c.shift(21) - 1.0
    mom = mom_12m - mom_1m

    roll_max = c.rolling(window=dd_window, min_periods=dd_window).max()
    dd = 1.0 - c / roll_max

    buy = (c > sma_slow) & (mom > float(mom_threshold)) & (dd < float(dd_max))
    sell = (c < sma_slow) | (mom < 0.0) | (dd > float(dd_max))

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_range_meanrev_signals(
    close: pd.Series,
    window: int = 20,
    z_entry: float = 1.0,
    z_exit: float = 0.0,
) -> pd.Series:
    c = close.astype(float)
    mean = c.rolling(window=window, min_periods=window).mean()
    std = c.rolling(window=window, min_periods=window).std()
    z = (c - mean) / std.replace(0, pd.NA)

    buy = z < -float(z_entry)
    sell = z > float(z_exit)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_vol_compression_breakout_signals(
    close: pd.Series,
    vol_window: int = 20,
    rank_window: int = 252,
    low_rank: float = 0.2,
    high_rank: float = 0.6,
    breakout_window: int = 20,
) -> pd.Series:
    c = close.astype(float)
    vol = c.pct_change().rolling(window=vol_window, min_periods=vol_window).std()
    vol_rank = vol.rolling(window=rank_window, min_periods=rank_window).apply(
        lambda x: float(pd.Series(x).rank(pct=True).iloc[-1]),
        raw=False,
    )

    hh_prev = c.rolling(window=breakout_window, min_periods=breakout_window).max().shift(1)
    ll_prev = c.rolling(window=breakout_window, min_periods=breakout_window).min().shift(1)

    buy = (vol_rank < float(low_rank)) & (c > hh_prev)
    sell = (vol_rank > float(high_rank)) | (c < ll_prev)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_vol_compression_breakout_loose_signals(
    close: pd.Series,
) -> pd.Series:
    return build_vol_compression_breakout_signals(
        close,
        low_rank=0.35,
        high_rank=0.50,
        breakout_window=15,
    )


def build_cost_aware_momentum_signals(
    prices: pd.DataFrame,
    slow: int = 200,
    mom_threshold: float = 0.02,
    atr_window: int = 14,
    atr_mult: float = 2.0,
    cost_pct: float = 0.012,
) -> pd.Series:
    c = prices["Close"].astype(float)
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    mom_12m = c / c.shift(252) - 1.0
    mom_1m = c / c.shift(21) - 1.0
    mom = mom_12m - mom_1m

    tr = pd.DataFrame(
        {
            "hl": (prices["High"] - prices["Low"]).abs(),
            "hc": (prices["High"] - c.shift(1)).abs(),
            "lc": (prices["Low"] - c.shift(1)).abs(),
        }
    ).max(axis=1)
    atr = tr.rolling(window=atr_window, min_periods=atr_window).mean()
    atr_pct = atr / c.replace(0, pd.NA)
    cost_gate = atr_pct * float(atr_mult) > float(cost_pct)

    buy = (c > sma_slow) & (mom > float(mom_threshold)) & cost_gate
    sell = (c < sma_slow) | (mom < 0.0) | (~cost_gate)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_vol_breakout_volume_signals(
    prices: pd.DataFrame,
    breakout_window: int = 20,
    vol_window: int = 20,
    vol_rank_window: int = 252,
    low_rank: float = 0.2,
    high_rank: float = 0.6,
    vol_z: float = 1.0,
) -> pd.Series:
    c = prices["Close"].astype(float)
    vol = c.pct_change().rolling(window=vol_window, min_periods=vol_window).std()
    vol_rank = vol.rolling(window=vol_rank_window, min_periods=vol_rank_window).apply(
        lambda x: float(pd.Series(x).rank(pct=True).iloc[-1]),
        raw=False,
    )

    vol_mean = prices["Volume"].rolling(window=vol_window, min_periods=vol_window).mean()
    vol_std = prices["Volume"].rolling(window=vol_window, min_periods=vol_window).std()
    vol_zscore = (prices["Volume"] - vol_mean) / vol_std.replace(0, pd.NA)

    hh_prev = c.rolling(window=breakout_window, min_periods=breakout_window).max().shift(1)
    ll_prev = c.rolling(window=breakout_window, min_periods=breakout_window).min().shift(1)

    buy = (vol_rank < float(low_rank)) & (c > hh_prev) & (vol_zscore > float(vol_z))
    sell = (vol_rank > float(high_rank)) | (c < ll_prev)

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[buy.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_vol_breakout_volume_loose_signals(
    prices: pd.DataFrame,
) -> pd.Series:
    return build_vol_breakout_volume_signals(
        prices,
        breakout_window=15,
        low_rank=0.35,
        high_rank=0.50,
        vol_z=0.5,
    )


def build_byma_combo_loose_signals(prices: pd.DataFrame) -> pd.Series:
    close = prices["Close"].astype(float)
    sig_a = build_vol_compression_breakout_loose_signals(close)
    sig_b = build_vol_breakout_volume_loose_signals(prices)

    buy = (sig_a == "BUY") | (sig_b == "BUY")
    sell = (sig_a == "SELL") | (sig_b == "SELL")

    sig = pd.Series("HOLD", index=close.index, dtype=str)
    sig[buy] = "BUY"
    sig[sell] = "SELL"
    return sig


def build_regime_cash_signals(close: pd.Series, slow: int = 200, fast: int = 50) -> pd.Series:
    c = close.astype(float)
    sma_fast = c.rolling(window=fast, min_periods=fast).mean()
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    trend_up = sma_fast > sma_slow
    sell = ~trend_up

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[trend_up.fillna(False)] = "BUY"
    sig[sell.fillna(False)] = "SELL"
    return sig


def build_trend_breakout_signals(close: pd.Series) -> pd.Series:
    c = close.astype(float)
    sma50 = c.rolling(window=50, min_periods=50).mean()
    sma200 = c.rolling(window=200, min_periods=200).mean()

    hh20_prev = c.rolling(window=20, min_periods=20).max().shift(1)
    ll20_prev = c.rolling(window=20, min_periods=20).min().shift(1)

    trend_up = c > sma200
    trend_dn = c < sma200
    breakout_up = c > hh20_prev
    breakout_dn = c < ll20_prev

    sig = pd.Series("HOLD", index=c.index, dtype=str)
    sig[(trend_up & breakout_up).fillna(False)] = "BUY"
    sig[(trend_dn & breakout_dn).fillna(False)] = "SELL"
    return sig


def _safe_float(x: float) -> float:
    try:
        return float(x)
    except Exception:
        return float("nan")


def _is_byma_ticker(ticker: str) -> bool:
    t = str(ticker).strip().upper()
    return t.endswith(".BA")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS)
    ap.add_argument("--period", default="5y")
    ap.add_argument("--position-size-pct", type=float, default=None)
    ap.add_argument(
        "--strategy",
        default="breakout",
        choices=[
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
        ],
    )
    ap.add_argument("--out-dir", default="reports")
    ap.add_argument("--cfg-byma", default="configs/backtest.yaml")
    ap.add_argument("--cfg-us", default="configs/backtest_us.yaml")
    args = ap.parse_args()

    out_dir = (_ROOT / str(args.out_dir)).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg_byma = load_backtest_config((_ROOT / str(args.cfg_byma)).resolve())
    cfg_us = load_backtest_config((_ROOT / str(args.cfg_us)).resolve())
    if args.position_size_pct is not None:
        cfg_byma = replace(cfg_byma, position_size_pct=float(args.position_size_pct))
        cfg_us = replace(cfg_us, position_size_pct=float(args.position_size_pct))
    if args.strategy in {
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
    }:
        cfg_byma = replace(cfg_byma, allow_short=False)
        cfg_us = replace(cfg_us, allow_short=False)

    if args.strategy in {"trend_mom_atr", "trend_mom_atr_voltarget", "dual_mom_atr", "dual_mom_atr_voltarget"}:
        cfg_byma = replace(cfg_byma, use_atr_stop=True, atr_window=14, atr_mult=3.0)
        cfg_us = replace(cfg_us, use_atr_stop=True, atr_window=14, atr_mult=3.0)

    if args.strategy == "random_trail":
        cfg_byma = replace(cfg_byma, use_trailing_stop=True, trailing_stop_pct=0.05)
        cfg_us = replace(cfg_us, use_trailing_stop=True, trailing_stop_pct=0.05)

    if args.strategy in {"trend_mom_voltarget", "trend_mom_atr_voltarget", "dual_mom_voltarget", "dual_mom_atr_voltarget", "dual_mom_slope_voltarget", "dual_mom_volspike_voltarget"}:
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.25,
            vol_window=20,
            min_position_size_pct=2.0,
            max_position_size_pct=15.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.25,
            vol_window=20,
            min_position_size_pct=2.0,
            max_position_size_pct=15.0,
        )

    if args.strategy == "dual_mom_voltarget_aggr":
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.30,
            vol_window=20,
            min_position_size_pct=5.0,
            max_position_size_pct=30.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.30,
            vol_window=20,
            min_position_size_pct=5.0,
            max_position_size_pct=30.0,
        )

    if args.strategy == "dual_mom_voltarget_boost50":
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.35,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=50.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.35,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=50.0,
        )

    if args.strategy == "dual_mom_voltarget_boost70":
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.40,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=70.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.40,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=70.0,
        )

    if args.strategy == "dual_mom_voltarget_boost100":
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.50,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=100.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.50,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=100.0,
        )

    if args.strategy == "dual_mom_voltarget_boost150":
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.55,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=150.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.55,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=150.0,
        )

    if args.strategy == "dual_mom_voltarget_boost200":
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.65,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=200.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.65,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=200.0,
        )

    if args.strategy in {"dual_mom_voltarget_boost100_slow150", "dual_mom_voltarget_boost100_slow250"}:
        cfg_byma = replace(
            cfg_byma,
            use_vol_target=True,
            target_vol_annual=0.50,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=100.0,
        )
        cfg_us = replace(
            cfg_us,
            use_vol_target=True,
            target_vol_annual=0.50,
            vol_window=20,
            min_position_size_pct=10.0,
            max_position_size_pct=100.0,
        )

    rows: list[dict[str, object]] = []
    for ticker in list(args.tickers):
        ticker_u = str(ticker).strip()
        if not ticker_u:
            continue

        result: dict[str, object] = {
            "ticker": ticker_u,
            "strategy": str(args.strategy),
            "period": str(args.period),
            "market": "BYMA" if _is_byma_ticker(ticker_u) else "US",
            "error": "",
        }

        try:
            prices = fetch_history(ticker_u, str(args.period))
            if prices.empty or "Close" not in prices.columns:
                result["error"] = "no_price_data"
                rows.append(result)
                continue

            close = prices["Close"].dropna()
            if close.empty:
                result["error"] = "no_close_data"
                rows.append(result)
                continue

            if args.strategy == "trend":
                signals = build_trend_breakout_signals(close)
            elif args.strategy == "trend_vol":
                signals = build_trend_vol_signals(close)
            elif args.strategy == "trend_rsi":
                signals = build_trend_rsi_signals(close)
            elif args.strategy == "sma_cross":
                signals = build_sma_crossover_signals(close)
            elif args.strategy == "trend_filter":
                signals = build_trend_filter_signals(close)
            elif args.strategy == "trend_mom":
                signals = build_trend_momentum_signals(close)
            elif args.strategy == "trend_mom_6_1":
                signals = build_trend_momentum_param_signals(close, mom_long=126, mom_short=21)
            elif args.strategy == "trend_mom_12_3":
                signals = build_trend_momentum_param_signals(close, mom_long=252, mom_short=63)
            elif args.strategy == "trend_mom_vol_25":
                signals = build_trend_momentum_vol_signals(close, vol_target=0.25)
            elif args.strategy == "trend_mom_vol_30":
                signals = build_trend_momentum_vol_signals(close, vol_target=0.30)
            elif args.strategy == "trend_mom_atr":
                signals = build_trend_momentum_signals(close)
            elif args.strategy == "trend_mom_voltarget":
                signals = build_trend_momentum_signals(close)
            elif args.strategy == "trend_mom_atr_voltarget":
                signals = build_trend_momentum_signals(close)
            elif args.strategy == "random_trail":
                rng = np.random.default_rng(42)
                sig = pd.Series("HOLD", index=close.index, dtype=str)
                for i in range(0, len(sig), 20):
                    if rng.random() < 0.5:
                        sig.iloc[i] = "BUY"
                signals = sig
            elif args.strategy == "dual_mom":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_1pct":
                signals = build_dual_momentum_signals(close, mom_threshold=0.01)
            elif args.strategy == "dual_mom_3pct":
                signals = build_dual_momentum_signals(close, mom_threshold=0.03)
            elif args.strategy == "dual_mom_voltarget":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_adapt":
                signals = build_dual_momentum_adapt_signals(close)
            elif args.strategy == "dual_mom_adapt_z1":
                signals = build_dual_momentum_adapt_signals(close, z_threshold=1.0)
            elif args.strategy == "dual_mom_atr":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_atr_voltarget":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_voltarget_aggr":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_5pct":
                signals = build_dual_momentum_signals(close, mom_threshold=0.05)
            elif args.strategy == "dual_mom_voltarget_boost50":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_voltarget_boost70":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_voltarget_boost100":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_voltarget_boost150":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_voltarget_boost200":
                signals = build_dual_momentum_signals(close)
            elif args.strategy == "dual_mom_slow150":
                signals = build_dual_momentum_signals(close, slow=150)
            elif args.strategy == "dual_mom_slow250":
                signals = build_dual_momentum_signals(close, slow=250)
            elif args.strategy == "dual_mom_voltarget_boost100_slow150":
                signals = build_dual_momentum_signals(close, slow=150)
            elif args.strategy == "dual_mom_voltarget_boost100_slow250":
                signals = build_dual_momentum_signals(close, slow=250)
            elif args.strategy == "dual_mom_slope":
                signals = build_dual_momentum_slope_signals(close)
            elif args.strategy == "dual_mom_slope_voltarget":
                signals = build_dual_momentum_slope_signals(close)
            elif args.strategy == "dual_mom_volspike":
                signals = build_dual_momentum_vol_spike_signals(close)
            elif args.strategy == "dual_mom_volspike_voltarget":
                signals = build_dual_momentum_vol_spike_signals(close)
            elif args.strategy == "dual_mom_dd8":
                signals = build_dual_momentum_dd_guard_signals(close, dd_max=0.08)
            elif args.strategy == "dual_mom_dd10":
                signals = build_dual_momentum_dd_guard_signals(close, dd_max=0.10)
            elif args.strategy == "range_meanrev":
                signals = build_range_meanrev_signals(close, window=20, z_entry=1.0, z_exit=0.0)
            elif args.strategy == "range_meanrev_tight":
                signals = build_range_meanrev_signals(close, window=20, z_entry=0.7, z_exit=0.0)
            elif args.strategy == "vol_compression_breakout":
                signals = build_vol_compression_breakout_signals(close)
            elif args.strategy == "vol_compression_breakout_loose":
                signals = build_vol_compression_breakout_loose_signals(close)
            elif args.strategy == "cost_aware_mom":
                signals = build_cost_aware_momentum_signals(prices)
            elif args.strategy == "vol_breakout_volume":
                signals = build_vol_breakout_volume_signals(prices)
            elif args.strategy == "vol_breakout_volume_loose":
                signals = build_vol_breakout_volume_loose_signals(prices)
            elif args.strategy == "byma_combo_loose":
                signals = build_byma_combo_loose_signals(prices)
            elif args.strategy == "regime_cash":
                signals = build_regime_cash_signals(close)
            else:
                signals = build_breakout_signals(close)
            cfg = cfg_byma if _is_byma_ticker(ticker_u) else cfg_us
            engine = BacktestEngine(cfg)
            curve = engine.run(prices, signals)
            metrics = compute_metrics(trades=engine.trades, equity_curve=curve)

            equity_start = _safe_float(curve["equity"].iloc[0]) if not curve.empty else float("nan")
            equity_end = _safe_float(curve["equity"].iloc[-1]) if not curve.empty else float("nan")
            total_return_pct = (
                (equity_end / equity_start - 1.0) * 100.0
                if equity_start and pd.notna(equity_start) and equity_start != 0 and pd.notna(equity_end)
                else float("nan")
            )

            buy_hold_return_pct = (close.iloc[-1] / close.iloc[0] - 1.0) * 100.0
            buy_hold_equity_end = cfg.initial_capital * (close.iloc[-1] / close.iloc[0])

            result.update(
                {
                    "start": str(prices.index.min().date()) if isinstance(prices.index, pd.DatetimeIndex) else "",
                    "end": str(prices.index.max().date()) if isinstance(prices.index, pd.DatetimeIndex) else "",
                    "n_days": int(len(prices)),
                    "equity_start": float(equity_start) if pd.notna(equity_start) else float("nan"),
                    "equity_end": float(equity_end) if pd.notna(equity_end) else float("nan"),
                    "total_return_pct": float(total_return_pct),
                    "buy_hold_return_pct": float(buy_hold_return_pct),
                    "buy_hold_equity_end": float(buy_hold_equity_end),
                    "trades": int(metrics.total_trades),
                    "sharpe": float(metrics.sharpe),
                    "profit_factor": float(metrics.profit_factor),
                    "max_drawdown_pct": float(metrics.max_drawdown_pct),
                    "win_rate": float(metrics.win_rate),
                    "avg_win": float(metrics.avg_win),
                    "avg_loss": float(metrics.avg_loss),
                    "avg_win_loss_ratio": float(metrics.avg_win_loss_ratio),
                    "expectancy": float(metrics.expectancy),
                }
            )

        except Exception as e:
            result["error"] = f"{type(e).__name__}:{e}"

        rows.append(result)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"backtest_universe_{ts}.csv"
    df_out = pd.DataFrame(rows)
    df_out.to_csv(out_path, index=False, encoding="utf-8")

    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
