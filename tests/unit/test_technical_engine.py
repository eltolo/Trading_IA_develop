import pandas as pd

from debate_trading.utils.technical_engine import _rsi, _sma


def test_sma_deterministic():
    s = pd.Series([1, 2, 3, 4, 5])
    out = _sma(s, 3)
    assert float(out.iloc[-1]) == 4.0


def test_rsi_bounds():
    s = pd.Series([1, 2, 3, 2, 2.5, 3, 2.8, 3.2, 3.1, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 4.0])
    rsi = _rsi(s, 14).iloc[-1]
    assert 0 <= float(rsi) <= 100
