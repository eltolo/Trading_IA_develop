from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestConfig:
    initial_capital: float = 100_000.0
    slippage_bps: float = 10.0
    commission_bps: float = 10.0
    position_size_pct: float = 5.0
    stop_lookback: int = 10
    allow_short: bool = True

    use_atr_stop: bool = False
    atr_window: int = 14
    atr_mult: float = 3.0

    use_trailing_stop: bool = False
    trailing_stop_pct: float = 0.05

    use_vol_target: bool = False
    target_vol_annual: float = 0.25
    vol_window: int = 20
    min_position_size_pct: Optional[float] = None
    max_position_size_pct: Optional[float] = None

    rollover_bps_per_year: float = 0.0

    commission_buy_pct: Optional[float] = None
    market_fee_buy_pct: Optional[float] = None
    commission_sell_pct: Optional[float] = None
    market_fee_sell_pct: Optional[float] = None
    intraday_sell_bonus: bool = False
    intraday_sell_bonus_waives: str = "commission_only"


@dataclass(frozen=True)
class Trade:
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    side: str
    entry_price: float
    exit_price: float
    qty: float
    pnl: float
    pnl_pct: float
    reason_exit: str


@dataclass(frozen=True)
class BacktestMetrics:
    total_trades: int
    win_rate: float
    avg_win: float
    avg_loss: float
    avg_win_loss_ratio: float
    profit_factor: float
    expectancy: float
    sharpe: float
    max_drawdown_pct: float


class BacktestEngine:
    def __init__(self, cfg: Optional[BacktestConfig] = None) -> None:
        self.cfg = cfg or BacktestConfig()
        self.trades: list[Trade] = []

    def run(self, prices: pd.DataFrame, signals: pd.Series) -> pd.DataFrame:
        if prices is None or prices.empty:
            return pd.DataFrame()

        if not isinstance(prices.index, pd.DatetimeIndex):
            raise ValueError("prices_index_must_be_datetime")

        req_cols = {"Open", "High", "Low", "Close"}
        if not req_cols.issubset(set(prices.columns)):
            missing = sorted(req_cols - set(prices.columns))
            raise ValueError(f"prices_missing_columns:{','.join(missing)}")

        px = prices.copy()
        px = px.sort_index()
        sig = signals.reindex(px.index).fillna("HOLD").astype(str)

        close = px["Close"].astype(float)
        ll10_prev = close.rolling(window=int(self.cfg.stop_lookback), min_periods=int(self.cfg.stop_lookback)).min().shift(1)
        hh10_prev = close.rolling(window=int(self.cfg.stop_lookback), min_periods=int(self.cfg.stop_lookback)).max().shift(1)

        tr = pd.DataFrame(
            {
                "hl": (px["High"] - px["Low"]).abs(),
                "hc": (px["High"] - close.shift(1)).abs(),
                "lc": (px["Low"] - close.shift(1)).abs(),
            }
        ).max(axis=1)
        atr_prev = tr.rolling(window=int(self.cfg.atr_window), min_periods=int(self.cfg.atr_window)).mean().shift(1)

        vol_prev = close.pct_change().rolling(window=int(self.cfg.vol_window), min_periods=int(self.cfg.vol_window)).std().shift(1) * np.sqrt(252.0)

        equity = float(self.cfg.initial_capital)
        position_side: Optional[str] = None  # LONG/SHORT
        qty: float = 0.0
        entry_time: Optional[pd.Timestamp] = None
        entry_price: Optional[float] = None
        stop_level: Optional[float] = None
        entry_equity: Optional[float] = None
        peak_price: Optional[float] = None

        self.trades = []
        rows: list[dict[str, object]] = []

        idx = list(px.index)
        for i in range(len(idx) - 1):
            t = idx[i]
            t_next = idx[i + 1]

            o_next = float(px.loc[t_next, "Open"])
            h_next = float(px.loc[t_next, "High"])
            l_next = float(px.loc[t_next, "Low"])
            c_next = float(px.loc[t_next, "Close"])

            s = sig.loc[t].upper().strip()

            exit_reason: Optional[str] = None
            exit_price_raw: Optional[float] = None

            if position_side == "LONG":
                if peak_price is None:
                    peak_price = float(entry_price) if entry_price is not None else float(c_next)
                peak_price = max(float(peak_price), float(h_next))

                if bool(self.cfg.use_trailing_stop) and peak_price is not None:
                    trailing_level = float(peak_price) * (1.0 - float(self.cfg.trailing_stop_pct))
                    if stop_level is None or trailing_level > float(stop_level):
                        stop_level = float(trailing_level)

                if stop_level is not None and l_next <= float(stop_level):
                    exit_reason = "STOP"
                    exit_price_raw = min(o_next, float(stop_level))
                elif s == "SELL":
                    exit_reason = "SIGNAL"
                    exit_price_raw = o_next

            elif position_side == "SHORT":
                if stop_level is not None and h_next >= float(stop_level):
                    exit_reason = "STOP"
                    exit_price_raw = max(o_next, float(stop_level))
                elif s == "BUY":
                    exit_reason = "SIGNAL"
                    exit_price_raw = o_next

            if exit_reason is not None and exit_price_raw is not None:
                if position_side == "LONG":
                    exit_px = apply_costs(
                        exit_price_raw,
                        side="SELL",
                        slippage_bps=self.cfg.slippage_bps,
                        commission_bps=self.cfg.commission_bps,
                        commission_buy_pct=self.cfg.commission_buy_pct,
                        market_fee_buy_pct=self.cfg.market_fee_buy_pct,
                        commission_sell_pct=self.cfg.commission_sell_pct,
                        market_fee_sell_pct=self.cfg.market_fee_sell_pct,
                        intraday_sell_bonus=bool(self.cfg.intraday_sell_bonus),
                        intraday_sell_bonus_waives=str(self.cfg.intraday_sell_bonus_waives),
                        entry_time=entry_time,
                        exit_time=t_next,
                    )
                    pnl = qty * (exit_px - float(entry_price))
                else:
                    exit_px = apply_costs(
                        exit_price_raw,
                        side="BUY",
                        slippage_bps=self.cfg.slippage_bps,
                        commission_bps=self.cfg.commission_bps,
                        commission_buy_pct=self.cfg.commission_buy_pct,
                        market_fee_buy_pct=self.cfg.market_fee_buy_pct,
                        commission_sell_pct=self.cfg.commission_sell_pct,
                        market_fee_sell_pct=self.cfg.market_fee_sell_pct,
                        intraday_sell_bonus=bool(self.cfg.intraday_sell_bonus),
                        intraday_sell_bonus_waives=str(self.cfg.intraday_sell_bonus_waives),
                        entry_time=entry_time,
                        exit_time=t_next,
                    )
                    pnl = qty * (float(entry_price) - exit_px)

                equity = float(equity + pnl)
                pnl_pct = float(pnl / float(entry_equity)) if entry_equity and entry_equity != 0 else float("nan")

                self.trades.append(
                    Trade(
                        entry_time=pd.Timestamp(entry_time),
                        exit_time=pd.Timestamp(t_next),
                        side=str(position_side),
                        entry_price=float(entry_price),
                        exit_price=float(exit_px),
                        qty=float(qty),
                        pnl=float(pnl),
                        pnl_pct=float(pnl_pct),
                        reason_exit=str(exit_reason),
                    )
                )

                position_side = None
                qty = 0.0
                entry_time = None
                entry_price = None
                stop_level = None
                entry_equity = None
                peak_price = None

            if position_side is None:
                if s == "BUY":
                    stop = ll10_prev.loc[t]
                    if bool(self.cfg.use_atr_stop):
                        stop = float(o_next) - float(self.cfg.atr_mult) * float(atr_prev.loc[t]) if pd.notna(atr_prev.loc[t]) else float("nan")
                    if bool(self.cfg.use_trailing_stop):
                        stop = float(o_next) * (1.0 - float(self.cfg.trailing_stop_pct))

                    if pd.notna(stop) and o_next > 0:
                        entry_px = apply_costs(
                            o_next,
                            side="BUY",
                            slippage_bps=self.cfg.slippage_bps,
                            commission_bps=self.cfg.commission_bps,
                            commission_buy_pct=self.cfg.commission_buy_pct,
                            market_fee_buy_pct=self.cfg.market_fee_buy_pct,
                            commission_sell_pct=self.cfg.commission_sell_pct,
                            market_fee_sell_pct=self.cfg.market_fee_sell_pct,
                            intraday_sell_bonus=bool(self.cfg.intraday_sell_bonus),
                            intraday_sell_bonus_waives=str(self.cfg.intraday_sell_bonus_waives),
                            entry_time=t_next,
                            exit_time=None,
                        )
                        alloc_pct = float(self.cfg.position_size_pct) / 100.0
                        if bool(self.cfg.use_vol_target):
                            vol_t = vol_prev.loc[t]
                            if pd.notna(vol_t) and float(vol_t) > 0.0:
                                alloc_pct = alloc_pct * float(self.cfg.target_vol_annual) / float(vol_t)

                        min_pct = self.cfg.min_position_size_pct
                        max_pct = self.cfg.max_position_size_pct
                        if min_pct is not None:
                            alloc_pct = max(float(min_pct) / 100.0, alloc_pct)
                        if max_pct is not None:
                            alloc_pct = min(float(max_pct) / 100.0, alloc_pct)

                        alloc = float(equity) * float(alloc_pct)
                        qty = float(alloc / entry_px)
                        position_side = "LONG"
                        entry_time = pd.Timestamp(t_next)
                        entry_price = float(entry_px)
                        stop_level = float(stop)
                        entry_equity = float(equity)
                        peak_price = float(entry_px)

                elif s == "SELL" and bool(self.cfg.allow_short):
                    stop = hh10_prev.loc[t]
                    if bool(self.cfg.use_atr_stop):
                        stop = float(o_next) + float(self.cfg.atr_mult) * float(atr_prev.loc[t]) if pd.notna(atr_prev.loc[t]) else float("nan")

                    if pd.notna(stop) and o_next > 0:
                        entry_px = apply_costs(
                            o_next,
                            side="SELL",
                            slippage_bps=self.cfg.slippage_bps,
                            commission_bps=self.cfg.commission_bps,
                            commission_buy_pct=self.cfg.commission_buy_pct,
                            market_fee_buy_pct=self.cfg.market_fee_buy_pct,
                            commission_sell_pct=self.cfg.commission_sell_pct,
                            market_fee_sell_pct=self.cfg.market_fee_sell_pct,
                            intraday_sell_bonus=bool(self.cfg.intraday_sell_bonus),
                            intraday_sell_bonus_waives=str(self.cfg.intraday_sell_bonus_waives),
                            entry_time=t_next,
                            exit_time=None,
                        )
                        alloc_pct = float(self.cfg.position_size_pct) / 100.0
                        if bool(self.cfg.use_vol_target):
                            vol_t = vol_prev.loc[t]
                            if pd.notna(vol_t) and float(vol_t) > 0.0:
                                alloc_pct = alloc_pct * float(self.cfg.target_vol_annual) / float(vol_t)

                        min_pct = self.cfg.min_position_size_pct
                        max_pct = self.cfg.max_position_size_pct
                        if min_pct is not None:
                            alloc_pct = max(float(min_pct) / 100.0, alloc_pct)
                        if max_pct is not None:
                            alloc_pct = min(float(max_pct) / 100.0, alloc_pct)

                        alloc = float(equity) * float(alloc_pct)
                        qty = float(alloc / entry_px)
                        position_side = "SHORT"
                        entry_time = pd.Timestamp(t_next)
                        entry_price = float(entry_px)
                        stop_level = float(stop)
                        entry_equity = float(equity)

            if position_side == "LONG":
                mtm = qty * (c_next - float(entry_price))
            elif position_side == "SHORT":
                mtm = qty * (float(entry_price) - c_next)
            else:
                mtm = 0.0

            if position_side == "LONG":
                notional = abs(qty * c_next)
            elif position_side == "SHORT":
                notional = abs(qty * c_next)
            else:
                notional = 0.0

            rollover_cost = 0.0
            if position_side is not None and float(self.cfg.rollover_bps_per_year) != 0.0:
                daily_rate = float(self.cfg.rollover_bps_per_year) / 10_000.0 / 252.0
                rollover_cost = float(notional) * float(daily_rate)
                equity = float(equity - rollover_cost)

            equity_marked = float(equity + mtm)
            exposure_pct = float(notional / equity_marked) if equity_marked != 0 else 0.0

            rows.append(
                {
                    "time": t_next,
                    "equity": float(equity + mtm),
                    "cash_equity": float(equity),
                    "position": position_side or "FLAT",
                    "qty": float(qty) if position_side else 0.0,
                    "entry_price": float(entry_price) if entry_price is not None else float("nan"),
                    "stop_level": float(stop_level) if stop_level is not None else float("nan"),
                    "signal_t": str(s),
                    "notional": float(notional),
                    "exposure_pct": float(exposure_pct),
                    "rollover_cost": float(rollover_cost),
                }
            )

        out = pd.DataFrame(rows).set_index("time")
        out.index = pd.DatetimeIndex(out.index)
        out["equity_return_1d"] = out["equity"].pct_change().astype(float)
        return out


def apply_costs(
    price: float,
    *,
    side: str,
    slippage_bps: float,
    commission_bps: float,
    commission_buy_pct: Optional[float] = None,
    market_fee_buy_pct: Optional[float] = None,
    commission_sell_pct: Optional[float] = None,
    market_fee_sell_pct: Optional[float] = None,
    intraday_sell_bonus: bool = False,
    intraday_sell_bonus_waives: str = "commission_only",
    entry_time: Optional[pd.Timestamp] = None,
    exit_time: Optional[pd.Timestamp] = None,
) -> float:
    p = float(price)
    slip = float(slippage_bps) / 10_000.0

    side_u = side.upper()
    has_pct_fees = (
        commission_buy_pct is not None
        or market_fee_buy_pct is not None
        or commission_sell_pct is not None
        or market_fee_sell_pct is not None
    )

    if has_pct_fees:
        buy_comm = float(commission_buy_pct or 0.0)
        buy_mkt = float(market_fee_buy_pct or 0.0)
        sell_comm = float(commission_sell_pct or 0.0)
        sell_mkt = float(market_fee_sell_pct or 0.0)

        if intraday_sell_bonus and side_u in {"SELL", "SHORT"} and entry_time is not None and exit_time is not None:
            try:
                if pd.Timestamp(entry_time).date() == pd.Timestamp(exit_time).date():
                    waives = (intraday_sell_bonus_waives or "commission_only").strip().lower()
                    if waives in {"all", "commission_and_market", "commission+market"}:
                        sell_comm = 0.0
                        sell_mkt = 0.0
                    else:
                        sell_comm = 0.0
            except Exception:
                pass

        if side_u in {"BUY", "LONG"}:
            return p * (1.0 + slip + buy_comm + buy_mkt)
        if side_u in {"SELL", "SHORT"}:
            return p * (1.0 - slip - sell_comm - sell_mkt)

        return p

    comm = float(commission_bps) / 10_000.0

    if side_u in {"BUY", "LONG"}:
        return p * (1.0 + slip + comm)
    if side_u in {"SELL", "SHORT"}:
        return p * (1.0 - slip - comm)
    return p


def sharpe_ratio(daily_returns: pd.Series) -> float:
    r = daily_returns.dropna().astype(float)
    if r.empty:
        return float("nan")
    mu = float(r.mean())
    sd = float(r.std(ddof=1))
    if sd == 0.0:
        return float("nan")
    return float(mu / sd * np.sqrt(252.0))


def max_drawdown_pct(equity: pd.Series) -> float:
    e = equity.dropna().astype(float)
    if e.empty:
        return float("nan")
    peak = e.cummax()
    dd = (e / peak) - 1.0
    return float(dd.min() * 100.0)


def compute_metrics(*, trades: list[Trade], equity_curve: pd.DataFrame) -> BacktestMetrics:
    trade_pnls = np.array([float(t.pnl) for t in trades], dtype=float) if trades else np.array([], dtype=float)

    total_trades = int(len(trade_pnls))
    wins = trade_pnls[trade_pnls > 0]
    losses = trade_pnls[trade_pnls < 0]

    win_rate = float(len(wins) / total_trades) if total_trades else float("nan")
    avg_win = float(wins.mean()) if len(wins) else 0.0
    avg_loss = float(losses.mean()) if len(losses) else 0.0
    avg_win_loss_ratio = float(abs(avg_win / avg_loss)) if avg_loss != 0.0 else float("inf")

    gross_win = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(abs(losses.sum())) if len(losses) else 0.0
    profit_factor = float(gross_win / gross_loss) if gross_loss > 0.0 else float("inf")

    expectancy = float(trade_pnls.mean()) if total_trades else float("nan")

    sharpe = float("nan")
    mdd = float("nan")
    if equity_curve is not None and not equity_curve.empty:
        if "equity_return_1d" in equity_curve.columns:
            sharpe = sharpe_ratio(equity_curve["equity_return_1d"])
        if "equity" in equity_curve.columns:
            mdd = max_drawdown_pct(equity_curve["equity"])

    return BacktestMetrics(
        total_trades=total_trades,
        win_rate=win_rate,
        avg_win=avg_win,
        avg_loss=avg_loss,
        avg_win_loss_ratio=avg_win_loss_ratio,
        profit_factor=profit_factor,
        expectancy=expectancy,
        sharpe=sharpe,
        max_drawdown_pct=mdd,
    )
