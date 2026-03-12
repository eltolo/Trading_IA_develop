from __future__ import annotations

import sys
import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uuid

import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if _SRC_DIR.exists():
    sys.path.insert(0, str(_SRC_DIR))

from debate_trading.utils.technical_engine import fetch_history
from debate_trading.evaluation.direction_20d import (
    Direction20DConfig,
    FeatureConfig,
    accuracy,
    align_pred_true,
    breakout_metrics,
    grid_search_trend_rsi,
    build_xy_dataset,
    future_return,
    label_distribution,
    label_direction_20d,
    macro_recall,
    per_class_precision_recall_f1,
    per_class_recall,
    predict_baseline_always_range,
    predict_baseline_momentum,
    predict_trend_rsi,
)


DEFAULT_TICKERS = ["SPY", "QQQ", "AAPL", "MSFT", "BTC-USD"]


def _safe_name(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in s)


def evaluate_one(
    *,
    ticker: str,
    start: str,
    end: str,
    cfg: Direction20DConfig,
    train_start: str,
    train_end: str,
    test_start: str,
    test_end: str,
) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import LabelEncoder, StandardScaler

    df = fetch_history(ticker, period="max")
    if df.empty or "Close" not in df.columns:
        return {
            "ticker": ticker,
            "error": "no_price_data",
        }

    df = df.loc[(df.index >= start) & (df.index <= end)]
    close = df["Close"].dropna()
    if close.empty:
        return {
            "ticker": ticker,
            "error": "no_close_series",
        }

    r_fwd = future_return(close, horizon=cfg.horizon_days)
    y_true = label_direction_20d(r_fwd, band_pct=cfg.band_pct)
    dist = label_distribution(y_true)

    pred_range = predict_baseline_always_range(y_true.index)
    pred_mom = predict_baseline_momentum(close)

    # Calibrate trend+RSI parameters on the train window using a recall(SUBE/BAJA) objective
    best_params, calib = grid_search_trend_rsi(
        close=close,
        y_true=y_true,
        train_start=train_start,
        train_end=train_end,
        fast_values=[10, 20, 30],
        slow_values=[60, 100, 150],
        rsi_low_values=[35.0, 40.0, 45.0],
        rsi_high_values=[55.0, 60.0, 65.0],
        rsi_window=14,
    )
    if best_params is None:
        pred_tr = predict_trend_rsi(close)
        best_params_dict: dict[str, Any] = {}
    else:
        pred_tr = predict_trend_rsi(
            close,
            fast=best_params.fast,
            slow=best_params.slow,
            rsi_window=best_params.rsi_window,
            rsi_low=best_params.rsi_low,
            rsi_high=best_params.rsi_high,
        )
        best_params_dict = {
            "fast": best_params.fast,
            "slow": best_params.slow,
            "rsi_window": best_params.rsi_window,
            "rsi_low": best_params.rsi_low,
            "rsi_high": best_params.rsi_high,
        }

    df_range = align_pred_true(pred_range, y_true)
    df_mom = align_pred_true(pred_mom, y_true)
    df_tr = align_pred_true(pred_tr, y_true)

    # --- ML dataset (features) ---
    X, y = build_xy_dataset(
        close=close,
        horizon_days=cfg.horizon_days,
        band_pct=cfg.band_pct,
        feature_cfg=FeatureConfig(),
    )

    def _mask_dates(index: pd.Index, start_s: str, end_s: str) -> pd.Series:
        return pd.Series((index >= start_s) & (index <= end_s), index=index)

    mask_train_xy = _mask_dates(X.index, train_start, train_end)
    mask_test_xy = _mask_dates(X.index, test_start, test_end)
    X_train = X.loc[mask_train_xy]
    y_train = y.loc[mask_train_xy]
    X_test = X.loc[mask_test_xy]
    y_test = y.loc[mask_test_xy]

    ml_out: dict[str, Any] = {}
    if len(X_train) < 200 or len(X_test) < 50:
        ml_out = {"error": "not_enough_samples", "n_train": int(len(X_train)), "n_test": int(len(X_test))}
    else:
        le = LabelEncoder()
        y_train_enc = le.fit_transform(y_train.astype(str))
        y_test_enc = le.transform(y_test.astype(str))

        models: dict[str, Any] = {
            "logreg": Pipeline(
                steps=[
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            max_iter=2000,
                            class_weight="balanced",
                            multi_class="auto",
                            n_jobs=None,
                            random_state=42,
                        ),
                    ),
                ]
            ),
            "hgb": Pipeline(
                steps=[
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "clf",
                        HistGradientBoostingClassifier(
                            max_depth=3,
                            learning_rate=0.06,
                            max_iter=300,
                            random_state=42,
                        ),
                    ),
                ]
            ),
        }

        for name, model in models.items():
            model.fit(X_train, y_train_enc)
            pred_test_enc = model.predict(X_test)
            pred_test = pd.Series(le.inverse_transform(pred_test_enc), index=X_test.index)
            df_ml_test = align_pred_true(pred_test, y_test)
            ml_out[name] = {
                "test": {
                    "n": int(len(df_ml_test)),
                    "accuracy": accuracy(df_ml_test),
                    "macro_recall": macro_recall(df_ml_test),
                    "per_class": per_class_precision_recall_f1(df_ml_test),
                    "breakout": breakout_metrics(df_ml_test),
                },
            }

    def _split(df_pt: pd.DataFrame) -> dict[str, pd.DataFrame]:
        idx = df_pt.index
        mask_train = pd.Series((idx >= train_start) & (idx <= train_end), index=idx)
        mask_test = pd.Series((idx >= test_start) & (idx <= test_end), index=idx)
        return {
            "train": df_pt.loc[mask_train.reindex(df_pt.index, fill_value=False)],
            "test": df_pt.loc[mask_test.reindex(df_pt.index, fill_value=False)],
            "all": df_pt,
        }

    splits = {
        "baseline_always_range": _split(df_range),
        "baseline_momentum": _split(df_mom),
        "trend_rsi": _split(df_tr),
    }

    def _metrics(df_pt: pd.DataFrame) -> dict[str, Any]:
        prf = per_class_precision_recall_f1(df_pt)
        return {
            "n": int(len(df_pt)),
            "accuracy": accuracy(df_pt),
            "macro_recall": macro_recall(df_pt),
            "per_class": prf,
            "breakout": breakout_metrics(df_pt),
        }

    return {
        "ticker": ticker,
        "n": int(len(df_range)),
        "cfg": asdict(cfg),
        "label_distribution": dist,
        "split": {
            "train": {"start": train_start, "end": train_end},
            "test": {"start": test_start, "end": test_end},
        },
        "baseline_always_range": {
            "all": _metrics(splits["baseline_always_range"]["all"]),
            "train": _metrics(splits["baseline_always_range"]["train"]),
            "test": _metrics(splits["baseline_always_range"]["test"]),
        },
        "baseline_momentum": {
            "all": _metrics(splits["baseline_momentum"]["all"]),
            "train": _metrics(splits["baseline_momentum"]["train"]),
            "test": _metrics(splits["baseline_momentum"]["test"]),
        },
        "trend_rsi": {
            "calibration": {"best_params": best_params_dict, **calib},
            "all": _metrics(splits["trend_rsi"]["all"]),
            "train": _metrics(splits["trend_rsi"]["train"]),
            "test": _metrics(splits["trend_rsi"]["test"]),
        },
        "ml": ml_out,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS)
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--train-start", default="2019-01-01")
    ap.add_argument("--train-end", default="2022-12-31")
    ap.add_argument("--test-start", default="2023-01-01")
    ap.add_argument("--test-end", default="2025-12-31")
    ap.add_argument("--band", type=float, default=0.05)
    ap.add_argument("--horizon", type=int, default=20)
    ap.add_argument("--out-dir", default="reports")
    ap.add_argument("--save-sqlite", action="store_true")
    ap.add_argument("--db-path", default="db/debate_trading.sqlite")
    args = ap.parse_args()

    cfg = Direction20DConfig(horizon_days=int(args.horizon), band_pct=float(args.band))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    results = [
        evaluate_one(
            ticker=t,
            start=str(args.start),
            end=str(args.end),
            cfg=cfg,
            train_start=str(args.train_start),
            train_end=str(args.train_end),
            test_start=str(args.test_start),
            test_end=str(args.test_end),
        )
        for t in args.tickers
    ]

    json_path = out_dir / f"eval_direction_20d_{ts}.json"
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    # Flatten minimal CSV for quick view
    rows = []
    for r in results:
        if "error" in r:
            rows.append({"ticker": r["ticker"], "error": r["error"]})
            continue

        dist = r.get("label_distribution", {})
        trend_test = r["trend_rsi"]["test"]
        trend_test_pc = trend_test["per_class"]
        trend_test_break = trend_test["breakout"]

        ml_logreg = (r.get("ml", {}) or {}).get("logreg", {})
        ml_hgb = (r.get("ml", {}) or {}).get("hgb", {})
        ml_logreg_test = ml_logreg.get("test", {})
        ml_hgb_test = ml_hgb.get("test", {})
        ml_logreg_pc = ml_logreg_test.get("per_class", {})
        ml_hgb_pc = ml_hgb_test.get("per_class", {})
        ml_logreg_break = ml_logreg_test.get("breakout", {})
        ml_hgb_break = ml_hgb_test.get("breakout", {})
        rows.append(
            {
                "ticker": r["ticker"],
                "n": r["n"],
                "band": r["cfg"]["band_pct"],
                "horizon": r["cfg"]["horizon_days"],
                "pct_sube": dist.get("SUBE"),
                "pct_baja": dist.get("BAJA"),
                "pct_rango": dist.get("RANGO"),
                "acc_range_test": r["baseline_always_range"]["test"]["accuracy"],
                "acc_mom_test": r["baseline_momentum"]["test"]["accuracy"],
                "acc_trend_rsi_test": trend_test["accuracy"],
                "recall_sube_test": trend_test_pc["SUBE"]["recall"],
                "recall_baja_test": trend_test_pc["BAJA"]["recall"],
                "precision_sube_test": trend_test_pc["SUBE"]["precision"],
                "precision_baja_test": trend_test_pc["BAJA"]["precision"],
                "f1_sube_test": trend_test_pc["SUBE"]["f1"],
                "f1_baja_test": trend_test_pc["BAJA"]["f1"],
                "breakout_precision_test": trend_test_break["precision"],
                "breakout_recall_test": trend_test_break["recall"],
                "breakout_f1_test": trend_test_break["f1"],
                "ml_logreg_acc_test": ml_logreg_test.get("accuracy"),
                "ml_logreg_recall_sube_test": (ml_logreg_pc.get("SUBE") or {}).get("recall"),
                "ml_logreg_recall_baja_test": (ml_logreg_pc.get("BAJA") or {}).get("recall"),
                "ml_logreg_precision_sube_test": (ml_logreg_pc.get("SUBE") or {}).get("precision"),
                "ml_logreg_precision_baja_test": (ml_logreg_pc.get("BAJA") or {}).get("precision"),
                "ml_logreg_breakout_recall_test": ml_logreg_break.get("recall"),
                "ml_logreg_breakout_precision_test": ml_logreg_break.get("precision"),
                "ml_logreg_breakout_f1_test": ml_logreg_break.get("f1"),
                "ml_hgb_acc_test": ml_hgb_test.get("accuracy"),
                "ml_hgb_recall_sube_test": (ml_hgb_pc.get("SUBE") or {}).get("recall"),
                "ml_hgb_recall_baja_test": (ml_hgb_pc.get("BAJA") or {}).get("recall"),
                "ml_hgb_precision_sube_test": (ml_hgb_pc.get("SUBE") or {}).get("precision"),
                "ml_hgb_precision_baja_test": (ml_hgb_pc.get("BAJA") or {}).get("precision"),
                "ml_hgb_breakout_recall_test": ml_hgb_break.get("recall"),
                "ml_hgb_breakout_precision_test": ml_hgb_break.get("precision"),
                "ml_hgb_breakout_f1_test": ml_hgb_break.get("f1"),
            }
        )

    csv_path = out_dir / f"eval_direction_20d_{ts}.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8")

    if bool(args.save_sqlite):
        from debate_trading.persistence.sqlite_store import SqliteRunStore

        store = SqliteRunStore(Path(str(args.db_path)))
        eval_id = uuid.uuid4().hex

        metrics_summary = {
            "report_paths": {"json": str(json_path), "csv": str(csv_path)},
            "rows": rows,
        }

        store.save_evaluation(
            eval_id=eval_id,
            eval_name="evaluate_direction_20d",
            tickers=list(args.tickers),
            cfg={"horizon": int(args.horizon), "band": float(args.band)},
            split={
                "train": {"start": str(args.train_start), "end": str(args.train_end)},
                "test": {"start": str(args.test_start), "end": str(args.test_end)},
            },
            metrics=metrics_summary,
        )
        print(f"OK: saved evaluation eval_id={eval_id} into {store.db_path}")

    print(f"OK: {json_path}")
    print(f"OK: {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
