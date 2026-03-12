from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

import yaml

from debate_trading.backtest.engine import BacktestConfig


def load_backtest_config(path: Path) -> BacktestConfig:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("invalid_backtest_yaml")

    byma = data.get("byma")
    if byma is not None and not isinstance(byma, dict):
        raise ValueError("invalid_byma_block")

    cfg = BacktestConfig(
        initial_capital=float(data.get("initial_capital", BacktestConfig().initial_capital)),
        position_size_pct=float(data.get("position_size_pct", BacktestConfig().position_size_pct)),
        stop_lookback=int(data.get("stop_lookback", BacktestConfig().stop_lookback)),
        slippage_bps=float(data.get("slippage_bps", BacktestConfig().slippage_bps)),
        commission_bps=float(data.get("commission_bps", BacktestConfig().commission_bps)),
        allow_short=bool(data.get("allow_short", BacktestConfig().allow_short)),
        use_atr_stop=bool(data.get("use_atr_stop", BacktestConfig().use_atr_stop)),
        atr_window=int(data.get("atr_window", BacktestConfig().atr_window)),
        atr_mult=float(data.get("atr_mult", BacktestConfig().atr_mult)),
        use_trailing_stop=bool(data.get("use_trailing_stop", BacktestConfig().use_trailing_stop)),
        trailing_stop_pct=float(data.get("trailing_stop_pct", BacktestConfig().trailing_stop_pct)),
        use_vol_target=bool(data.get("use_vol_target", BacktestConfig().use_vol_target)),
        target_vol_annual=float(data.get("target_vol_annual", BacktestConfig().target_vol_annual)),
        vol_window=int(data.get("vol_window", BacktestConfig().vol_window)),
        min_position_size_pct=float(data.get("min_position_size_pct")) if data.get("min_position_size_pct") is not None else None,
        max_position_size_pct=float(data.get("max_position_size_pct")) if data.get("max_position_size_pct") is not None else None,
        rollover_bps_per_year=float(data.get("rollover_bps_per_year", BacktestConfig().rollover_bps_per_year)),
        commission_buy_pct=float(byma.get("commission_buy_pct")) if byma and byma.get("commission_buy_pct") is not None else None,
        market_fee_buy_pct=float(byma.get("market_fee_buy_pct")) if byma and byma.get("market_fee_buy_pct") is not None else None,
        commission_sell_pct=float(byma.get("commission_sell_pct")) if byma and byma.get("commission_sell_pct") is not None else None,
        market_fee_sell_pct=float(byma.get("market_fee_sell_pct")) if byma and byma.get("market_fee_sell_pct") is not None else None,
        intraday_sell_bonus=bool(byma.get("intraday_sell_bonus")) if byma else False,
        intraday_sell_bonus_waives=str(byma.get("intraday_sell_bonus_waives")) if byma and byma.get("intraday_sell_bonus_waives") is not None else BacktestConfig().intraday_sell_bonus_waives,
    )

    return cfg


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for _ in range(10):
        if (cur / "configs" / "settings.yaml").exists():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return start.resolve()


def load_backtest_config_default(repo_root: Optional[Path] = None) -> BacktestConfig:
    root = repo_root.resolve() if repo_root is not None else find_repo_root(Path.cwd())
    path = root / "configs" / "backtest.yaml"
    return load_backtest_config(path)


def config_to_dict(cfg: BacktestConfig) -> dict[str, Any]:
    return asdict(cfg)
