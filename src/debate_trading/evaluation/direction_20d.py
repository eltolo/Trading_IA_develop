from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

import numpy as np
import pandas as pd


DirectionLabel = str


@dataclass(frozen=True)
class Direction20DConfig:
    horizon_days: int = 20
    band_pct: float = 0.05


@dataclass(frozen=True)
class FeatureConfig:
    rsi_window: int = 14
    vol_window: int = 20
    sma_fast: int = 20
    sma_slow: int = 60


def future_return(close: pd.Series, horizon: int) -> pd.Series:
    """Forward return: (close[t+h] / close[t]) - 1."""
    close = close.astype(float)
    return close.shift(-horizon) / close - 1.0


def build_features_from_close(close: pd.Series, cfg: Optional[FeatureConfig] = None) -> pd.DataFrame:
    """Build deterministic features from Close using only past information.

    The resulting features at time t depend only on close[:t].
    """
    if cfg is None:
        cfg = FeatureConfig()

    c = close.astype(float)
    df = pd.DataFrame(index=c.index)

    df["ret_1d"] = c.pct_change(1)
    df["ret_5d"] = c.pct_change(5)
    df["ret_20d"] = c.pct_change(20)

    sma_fast = c.rolling(window=cfg.sma_fast, min_periods=cfg.sma_fast).mean()
    sma_slow = c.rolling(window=cfg.sma_slow, min_periods=cfg.sma_slow).mean()
    df["sma_ratio"] = (sma_fast / sma_slow) - 1.0

    rsi = _rsi(c, window=cfg.rsi_window)
    df["rsi"] = rsi / 100.0

    ret = c.pct_change().dropna()
    vol = ret.rolling(window=cfg.vol_window, min_periods=cfg.vol_window).std()
    df["vol_20d"] = vol.reindex(df.index)

    df["price_z_20"] = (c - c.rolling(20, min_periods=20).mean()) / c.rolling(20, min_periods=20).std()

    return df


def build_xy_dataset(
    *,
    close: pd.Series,
    horizon_days: int,
    band_pct: float,
    feature_cfg: Optional[FeatureConfig] = None,
) -> tuple[pd.DataFrame, pd.Series]:
    r_fwd = future_return(close, horizon=horizon_days)
    y = label_direction_20d(r_fwd, band_pct=band_pct)
    X = build_features_from_close(close, cfg=feature_cfg)

    df = pd.concat([X, y.rename("y")], axis=1)
    df = df.dropna()
    return df.drop(columns=["y"]), df["y"]


def label_direction_20d(r_fwd: pd.Series, band_pct: float = 0.05) -> pd.Series:
    """Map forward return to SUBE/BAJA/RANGO with symmetric band."""
    band = float(band_pct)
    out = pd.Series(index=r_fwd.index, dtype="object")
    out.loc[r_fwd > band] = "SUBE"
    out.loc[r_fwd < -band] = "BAJA"
    out.loc[(r_fwd >= -band) & (r_fwd <= band)] = "RANGO"
    return out


def predict_baseline_momentum(close: pd.Series, fast: int = 20, slow: int = 60) -> pd.Series:
    """Simple baseline: if SMA(fast) > SMA(slow) => SUBE, < => BAJA, else RANGO."""
    c = close.astype(float)
    sma_fast = c.rolling(window=fast, min_periods=fast).mean()
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()

    out = pd.Series(index=c.index, dtype="object")
    out.loc[sma_fast > sma_slow] = "SUBE"
    out.loc[sma_fast < sma_slow] = "BAJA"
    out.loc[sma_fast == sma_slow] = "RANGO"
    return out


def predict_baseline_always_range(index: Iterable) -> pd.Series:
    return pd.Series(["RANGO"] * len(list(index)), index=list(index), dtype="object")


def _rsi(close: pd.Series, window: int = 14) -> pd.Series:
    c = close.astype(float)
    delta = c.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    avg_loss = loss.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def predict_trend_rsi(
    close: pd.Series,
    *,
    fast: int = 20,
    slow: int = 60,
    rsi_window: int = 14,
    rsi_low: float = 45.0,
    rsi_high: float = 55.0,
) -> pd.Series:
    c = close.astype(float)
    sma_fast = c.rolling(window=fast, min_periods=fast).mean()
    sma_slow = c.rolling(window=slow, min_periods=slow).mean()
    rsi = _rsi(c, window=rsi_window)

    out = pd.Series(index=c.index, dtype="object")
    out.loc[(sma_fast > sma_slow) & (rsi >= float(rsi_high))] = "SUBE"
    out.loc[(sma_fast < sma_slow) & (rsi <= float(rsi_low))] = "BAJA"
    out.loc[out.isna()] = "RANGO"
    return out


def align_pred_true(pred: pd.Series, true: pd.Series) -> pd.DataFrame:
    """Return df with pred/true filtered to rows where both are non-null."""
    df = pd.DataFrame({"pred": pred, "true": true})
    df = df.dropna()
    return df


def confusion_counts(df_pred_true: pd.DataFrame) -> dict[tuple[str, str], int]:
    counts: dict[tuple[str, str], int] = {}
    for p, t in zip(df_pred_true["pred"].astype(str), df_pred_true["true"].astype(str)):
        k = (p, t)
        counts[k] = counts.get(k, 0) + 1
    return counts


def accuracy(df_pred_true: pd.DataFrame) -> float:
    if df_pred_true.empty:
        return float("nan")
    return float((df_pred_true["pred"] == df_pred_true["true"]).mean())


def label_distribution(true: pd.Series, labels: Optional[list[str]] = None) -> dict[str, float]:
    if labels is None:
        labels = ["SUBE", "BAJA", "RANGO"]
    s = true.dropna().astype(str)
    n = int(len(s))
    if n == 0:
        return {lab: float("nan") for lab in labels}
    return {lab: float((s == lab).mean()) for lab in labels}


def per_class_precision_recall_f1(
    df_pred_true: pd.DataFrame,
    labels: Optional[list[str]] = None,
) -> dict[str, dict[str, float]]:
    if labels is None:
        labels = ["SUBE", "BAJA", "RANGO"]

    out: dict[str, dict[str, float]] = {}
    pred = df_pred_true["pred"].astype(str)
    true = df_pred_true["true"].astype(str)

    for lab in labels:
        tp = int(((pred == lab) & (true == lab)).sum())
        fp = int(((pred == lab) & (true != lab)).sum())
        fn = int(((pred != lab) & (true == lab)).sum())

        prec = tp / (tp + fp) if (tp + fp) > 0 else float("nan")
        rec = tp / (tp + fn) if (tp + fn) > 0 else float("nan")
        f1 = (
            (2 * prec * rec) / (prec + rec)
            if (prec == prec and rec == rec and (prec + rec) > 0)
            else float("nan")
        )

        out[lab] = {
            "precision": float(prec),
            "recall": float(rec),
            "f1": float(f1),
            "support": int((true == lab).sum()),
        }

    return out


def breakout_metrics(df_pred_true: pd.DataFrame) -> dict[str, float]:
    if df_pred_true.empty:
        return {"precision": float("nan"), "recall": float("nan"), "f1": float("nan")}

    pred_break = df_pred_true["pred"].astype(str) != "RANGO"
    true_break = df_pred_true["true"].astype(str) != "RANGO"

    tp = int((pred_break & true_break).sum())
    fp = int((pred_break & ~true_break).sum())
    fn = int((~pred_break & true_break).sum())

    prec = tp / (tp + fp) if (tp + fp) > 0 else float("nan")
    rec = tp / (tp + fn) if (tp + fn) > 0 else float("nan")
    f1 = (
        (2 * prec * rec) / (prec + rec)
        if (prec == prec and rec == rec and (prec + rec) > 0)
        else float("nan")
    )
    return {"precision": float(prec), "recall": float(rec), "f1": float(f1)}


def per_class_recall(df_pred_true: pd.DataFrame, labels: Optional[list[str]] = None) -> dict[str, float]:
    if labels is None:
        labels = ["SUBE", "BAJA", "RANGO"]

    out: dict[str, float] = {}
    for lab in labels:
        mask = df_pred_true["true"] == lab
        denom = int(mask.sum())
        if denom == 0:
            out[lab] = float("nan")
        else:
            out[lab] = float((df_pred_true.loc[mask, "pred"] == lab).mean())
    return out


def macro_recall(df_pred_true: pd.DataFrame, labels: Optional[list[str]] = None) -> float:
    rec = per_class_recall(df_pred_true, labels=labels)
    vals = [v for v in rec.values() if not np.isnan(v)]
    if not vals:
        return float("nan")
    return float(np.mean(vals))


@dataclass(frozen=True)
class TrendRsiParams:
    fast: int
    slow: int
    rsi_window: int
    rsi_low: float
    rsi_high: float


def grid_search_trend_rsi(
    *,
    close: pd.Series,
    y_true: pd.Series,
    train_start: str,
    train_end: str,
    fast_values: list[int],
    slow_values: list[int],
    rsi_low_values: list[float],
    rsi_high_values: list[float],
    rsi_window: int = 14,
) -> tuple[Optional[TrendRsiParams], dict[str, float]]:
    idx = y_true.index
    mask_train = pd.Series((idx >= train_start) & (idx <= train_end), index=idx)
    if int(mask_train.sum()) == 0:
        return None, {"score": float("nan")}

    best_params: Optional[TrendRsiParams] = None
    best_score = -1.0

    for fast in fast_values:
        for slow in slow_values:
            if slow <= fast:
                continue
            for rsi_low in rsi_low_values:
                for rsi_high in rsi_high_values:
                    if rsi_high <= rsi_low:
                        continue
                    pred = predict_trend_rsi(
                        close,
                        fast=fast,
                        slow=slow,
                        rsi_window=rsi_window,
                        rsi_low=rsi_low,
                        rsi_high=rsi_high,
                    )
                    df_pt = align_pred_true(pred, y_true)
                    df_pt = df_pt.loc[mask_train.reindex(df_pt.index, fill_value=False)]
                    if df_pt.empty:
                        continue
                    prf = per_class_precision_recall_f1(df_pt)
                    rec_sube = prf["SUBE"]["recall"]
                    rec_baja = prf["BAJA"]["recall"]
                    if np.isnan(rec_sube) or np.isnan(rec_baja):
                        continue
                    score = float((rec_sube + rec_baja) / 2.0)
                    if score > best_score:
                        best_score = score
                        best_params = TrendRsiParams(
                            fast=int(fast),
                            slow=int(slow),
                            rsi_window=int(rsi_window),
                            rsi_low=float(rsi_low),
                            rsi_high=float(rsi_high),
                        )

    return best_params, {"score": float(best_score)}
