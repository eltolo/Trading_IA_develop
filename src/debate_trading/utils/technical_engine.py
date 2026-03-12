import logging
import time
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

import matplotlib.pyplot as plt
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 24 * 60 * 60
CACHE_DIR = Path("outputs") / "datos"


def _safe_cache_name(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in text)


def _cache_path(ticker: str, period: str, auto_adjust: bool) -> Path:
    t = _safe_cache_name(str(ticker).upper())
    p = _safe_cache_name(str(period).lower())
    adj = "adj" if auto_adjust else "raw"
    return CACHE_DIR / f"{t}_{p}_{adj}.csv"


def _read_cached(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, index_col=0)
    if df.empty:
        return df

    df.index = pd.to_datetime(df.index, format="%Y-%m-%d", errors="coerce")
    df = df.loc[~df.index.isna()]

    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "Close" in df.columns:
        df = df.loc[df["Close"].notna()]

    return df


def _normalize_history_frame(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        t = str(ticker).upper()
        lvl0 = [str(x).upper() for x in df.columns.get_level_values(0)]
        lvl1 = [str(x).upper() for x in df.columns.get_level_values(1)]

        if t in lvl1:
            df = df.xs(t, level=1, axis=1)
        elif t in lvl0:
            df = df.xs(t, level=0, axis=1)
        else:
            df = df.droplevel(-1, axis=1)

    return df


def fetch_history(
    ticker: str,
    period: str = "max",
    *,
    auto_adjust: bool = True,
    ttl_seconds: int = CACHE_TTL_SECONDS,
) -> pd.DataFrame:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(ticker, period, auto_adjust)

    if path.exists():
        age = time.time() - path.stat().st_mtime
        if age <= float(ttl_seconds):
            try:
                df = _read_cached(path)
                logger.info("fetch_history cache hit: %s", path)
                return df
            except Exception as exc:
                logger.warning("fetch_history cache read failed: %s", exc)

    try:
        df = yf.download(ticker, period=period, auto_adjust=auto_adjust, progress=False)
        df = _normalize_history_frame(df, ticker)
        if df is None or df.empty:
            logger.warning("fetch_history empty data for %s", ticker)
            return pd.DataFrame()

        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        df.to_csv(path, encoding="utf-8")
        logger.info("fetch_history cache updated: %s", path)
        return df
    except Exception as exc:
        logger.warning("fetch_history failed: %s", exc)
        if path.exists():
            try:
                logger.info("fetch_history cache stale fallback: %s", path)
                return _read_cached(path)
            except Exception:
                pass
        return pd.DataFrame()

def compute_summary(ticker: str, period: str) -> Tuple[Optional[pd.DataFrame], Dict[str, Any]]:
    """Calcula resumen de precios."""
    try:
        data = yf.Ticker(ticker).history(period=period)
        if data.empty:
            return None, {}
        
        last_price = data['Close'].iloc[-1]
        prev_price = data['Close'].iloc[-2] if len(data) > 1 else last_price
        change = last_price - prev_price
        change_pct = (change / prev_price) * 100 if prev_price else 0.0
        
        summary = {
            "last_price": last_price,
            "change": change,
            "change_pct": change_pct,
            "volume": data['Volume'].iloc[-1],
            "high": data['High'].max(),
            "low": data['Low'].min()
        }
        return data, summary
    except Exception as e:
        logger.error(f"Error computing summary for {ticker}: {e}")
        return None, {}

def render_summary_text(summary: Dict[str, Any]) -> str:
    """Renderiza resumen en texto."""
    if not summary:
        return "Sin datos."
        
    return (
        f"Precio: {summary['last_price']:.2f}\n"
        f"Cambio: {summary['change']:.2f} ({summary['change_pct']:.2f}%)\n"
        f"Rango: {summary['low']:.2f} - {summary['high']:.2f}"
    )

def save_price_chart(ticker: str, period: str, out_dir: Path) -> Path:
    """Guarda gráfico de precios."""
    out_dir.mkdir(parents=True, exist_ok=True)
    
    data = yf.download(ticker, period=period, progress=False)
    if data.empty:
        raise ValueError(f"No data found for {ticker}")
        
    plt.figure(figsize=(10, 6))
    
    # Handle MultiIndex
    if isinstance(data.columns, pd.MultiIndex):
        try:
            y = data['Close'][ticker]
        except KeyError:
            y = data['Close'].iloc[:, 0]
    else:
        y = data['Close']
        
    plt.plot(y, label=ticker)
    plt.title(f"Precio {ticker} ({period})")
    plt.legend()
    plt.grid(True)
    
    out_path = out_dir / f"{ticker}_{period}.png"
    plt.savefig(out_path)
    plt.close()
    
    return out_path
