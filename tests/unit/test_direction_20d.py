from __future__ import annotations

import pandas as pd

from debate_trading.evaluation.direction_20d import (
    accuracy,
    align_pred_true,
    build_features_from_close,
    build_xy_dataset,
    breakout_metrics,
    FeatureConfig,
    future_return,
    label_distribution,
    label_direction_20d,
    per_class_precision_recall_f1,
)


def test_future_return_and_label_direction_20d() -> None:
    close = pd.Series([100.0, 105.0, 110.0, 90.0, 95.0])
    r2 = future_return(close, horizon=2)

    # t=0 => 110/100 - 1 = +10%
    # t=1 => 90/105 - 1 = -14.285...
    labels = label_direction_20d(r2, band_pct=0.05)

    assert labels.iloc[0] == "SUBE"
    assert labels.iloc[1] == "BAJA"


def test_accuracy_align_pred_true() -> None:
    pred = pd.Series(["SUBE", "BAJA", None, "RANGO"])
    true = pd.Series(["SUBE", "RANGO", "SUBE", "RANGO"])

    df = align_pred_true(pred, true)
    assert len(df) == 3
    assert accuracy(df) == (2 / 3)


def test_label_distribution_and_prf_and_breakout() -> None:
    true = pd.Series(["SUBE", "SUBE", "BAJA", "RANGO", "RANGO"])
    dist = label_distribution(true)
    assert dist["SUBE"] == 2 / 5
    assert dist["BAJA"] == 1 / 5
    assert dist["RANGO"] == 2 / 5

    pred = pd.Series(["SUBE", "RANGO", "BAJA", "RANGO", "SUBE"])
    df = align_pred_true(pred, true)

    prf = per_class_precision_recall_f1(df)
    # SUBE: tp=1 (idx0), fp=1 (idx4), fn=1 (idx1)
    assert prf["SUBE"]["precision"] == 1 / 2
    assert prf["SUBE"]["recall"] == 1 / 2
    # BAJA: perfect on idx2
    assert prf["BAJA"]["precision"] == 1.0
    assert prf["BAJA"]["recall"] == 1.0

    br = breakout_metrics(df)
    # predicted breakout on idx0,2,4 (3). true breakout on idx0,1,2 (3). tp=2 (idx0,2)
    assert br["precision"] == 2 / 3
    assert br["recall"] == 2 / 3


def test_build_features_from_close_has_expected_columns() -> None:
    idx = pd.date_range("2020-01-01", periods=120, freq="B")
    close = pd.Series(range(100, 220), index=idx, dtype=float)

    feats = build_features_from_close(close, cfg=FeatureConfig())
    assert set(
        [
            "ret_1d",
            "ret_5d",
            "ret_20d",
            "sma_ratio",
            "rsi",
            "vol_20d",
            "price_z_20",
        ]
    ).issubset(set(feats.columns))

    # should have NaNs at the beginning due to rolling windows (no lookahead)
    assert feats.iloc[:5].isna().any().any()


def test_build_xy_dataset_alignment() -> None:
    idx = pd.date_range("2020-01-01", periods=260, freq="B")
    close = pd.Series(range(100, 360), index=idx, dtype=float)

    X, y = build_xy_dataset(close=close, horizon_days=20, band_pct=0.05)
    assert len(X) == len(y)
    assert X.index.equals(y.index)
    assert set(y.unique()).issubset({"SUBE", "BAJA", "RANGO"})
