from __future__ import annotations

from datetime import datetime

import pandas as pd

from debate_trading.evaluation.direction_20d import Direction20DConfig
from scripts.evaluate_direction_20d import evaluate_one


def test_evaluate_one_offline(monkeypatch) -> None:
    idx = pd.date_range("2019-01-01", periods=900, freq="B")
    close = pd.Series(range(100, 1000), index=idx, dtype=float)
    df = pd.DataFrame({"Close": close})

    def fake_fetch_history(ticker: str, period: str):
        return df

    monkeypatch.setattr("debate_trading.utils.technical_engine.fetch_history", fake_fetch_history)

    res = evaluate_one(
        ticker="AAPL",
        start="2019-01-01",
        end="2022-12-31",
        cfg=Direction20DConfig(horizon_days=20, band_pct=0.05),
        train_start="2019-01-01",
        train_end="2021-12-31",
        test_start="2022-01-01",
        test_end="2022-12-31",
    )

    assert res["ticker"] == "AAPL"
    assert "error" not in res
    assert res["n"] > 0
    assert "label_distribution" in res
    assert "baseline_always_range" in res
    assert "baseline_momentum" in res
    assert "trend_rsi" in res

    assert "test" in res["trend_rsi"]
    assert "per_class" in res["trend_rsi"]["test"]
    assert "breakout" in res["trend_rsi"]["test"]

    assert "ml" in res
    assert "logreg" in res["ml"]
    assert "hgb" in res["ml"]
    assert "test" in res["ml"]["logreg"]
    assert "test" in res["ml"]["hgb"]
