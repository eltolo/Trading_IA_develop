from debate_trading.utils.parsing import extract_period, extract_ticker


def test_extract_ticker_simple():
    assert extract_ticker("precio GGAL.BA") == "GGAL.BA"


def test_extract_ticker_crypto():
    assert extract_ticker("ver BTC-USD") == "BTC-USD"


def test_extract_period_default():
    assert extract_period("precio AAPL") == "1y"


def test_extract_period_match():
    assert extract_period("grafico AAPL 5d") == "5d"
