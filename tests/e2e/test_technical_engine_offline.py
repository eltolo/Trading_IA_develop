from __future__ import annotations

from pathlib import Path

import pandas as pd

from debate_trading.utils import technical_engine


def _fake_price_df() -> pd.DataFrame:
    idx = pd.date_range("2024-01-01", periods=60, freq="D")
    close = pd.Series(range(100, 160), index=idx, dtype=float)

    df = pd.DataFrame(
        {
            "Open": close - 1,
            "High": close + 1,
            "Low": close - 2,
            "Close": close,
            "Adj Close": close,
            "Volume": 1000,
        },
        index=idx,
    )
    return df


def test_compute_summary_offline(monkeypatch):
    def fake_download(ticker: str, period: str, progress: bool, auto_adjust: bool):
        return _fake_price_df()

    monkeypatch.setattr(technical_engine.yf, "download", fake_download)

    summary, meta = technical_engine.compute_summary("AAPL", "1y")
    assert summary is not None
    assert summary.ticker == "AAPL"
    assert summary.period == "1y"
    assert summary.last_close == 159.0
    assert meta["rows"] == 60


def test_save_price_chart_offline(monkeypatch, tmp_path: Path):
    def fake_download(ticker: str, period: str, progress: bool, auto_adjust: bool):
        return _fake_price_df()

    monkeypatch.setattr(technical_engine.yf, "download", fake_download)

    out_dir = tmp_path / "charts"
    out_path = technical_engine.save_price_chart("AAPL", "1y", out_dir)
    assert out_path.exists()
    assert out_path.suffix.lower() == ".png"
