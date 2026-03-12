from __future__ import annotations

import json
import sys
import base64
import io
import wave
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import streamlit as st

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if _SRC_DIR.exists():
    sys.path.insert(0, str(_SRC_DIR))

from debate_trading.persistence.sqlite_store import SqliteRunStore
from debate_trading.utils.technical_engine import fetch_history


def _load_json(s: str) -> Any:
    try:
        return json.loads(s)
    except Exception:
        return s


def _try_float(x: Any) -> Optional[float]:
    try:
        if x is None:
            return None
        return float(x)
    except Exception:
        return None


def _grade(v: Optional[float], *, good: float, ok: float) -> str:
    if v is None:
        return "N/A"
    if v >= good:
        return "BIEN"
    if v >= ok:
        return "REGULAR"
    return "MAL"


def _color_for_grade(g: str) -> str:
    if g == "BIEN":
        return "background-color: #C6EFCE; color: #006100;"
    if g == "REGULAR":
        return "background-color: #FFEB9C; color: #9C6500;"
    if g == "MAL":
        return "background-color: #FFC7CE; color: #9C0006;"
    return ""


def _color_for_signal(sig: str) -> str:
    if sig == "BUY":
        return "background-color: #C6EFCE; color: #006100; padding: 10px 14px; border-radius: 10px; font-weight: 700;"
    if sig == "SELL":
        return "background-color: #FFC7CE; color: #9C0006; padding: 10px 14px; border-radius: 10px; font-weight: 700;"
    return "background-color: #E7EAF0; color: #111827; padding: 10px 14px; border-radius: 10px; font-weight: 700;"


def _beep_wav_b64(*, freq_hz: float = 880.0, ms: int = 250, sample_rate: int = 44100, volume: float = 0.25) -> str:
    n = int(sample_rate * (ms / 1000.0))
    frames = bytearray()
    for i in range(n):
        s = volume * (1.0 if ((i * freq_hz / sample_rate) % 1.0) < 0.5 else -1.0)
        v = int(max(-1.0, min(1.0, s)) * 32767)
        frames += int(v).to_bytes(2, byteorder="little", signed=True)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _rsi(close: pd.Series, window: int = 14) -> pd.Series:
    c = close.astype(float)
    delta = c.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    avg_loss = loss.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    return 100 - (100 / (1 + rs))


def _signal_from_prices(close: pd.Series) -> dict[str, Any]:
    c = close.astype(float).dropna()
    if len(c) < 80:
        return {"signal": "HOLD", "reason": "not_enough_bars"}

    sma20 = c.rolling(window=20, min_periods=20).mean()
    sma60 = c.rolling(window=60, min_periods=60).mean()
    rsi14 = _rsi(c, window=14)
    hh20_prev = c.rolling(window=20, min_periods=20).max().shift(1)
    ll20_prev = c.rolling(window=20, min_periods=20).min().shift(1)
    ll10_prev = c.rolling(window=10, min_periods=10).min().shift(1)
    hh10_prev = c.rolling(window=10, min_periods=10).max().shift(1)

    last_idx = c.index[-1]
    last_close = float(c.iloc[-1])
    v_sma20 = float(sma20.iloc[-1]) if pd.notna(sma20.iloc[-1]) else None
    v_sma60 = float(sma60.iloc[-1]) if pd.notna(sma60.iloc[-1]) else None
    v_rsi14 = float(rsi14.iloc[-1]) if pd.notna(rsi14.iloc[-1]) else None
    v_hh20 = float(hh20_prev.iloc[-1]) if pd.notna(hh20_prev.iloc[-1]) else None
    v_ll20 = float(ll20_prev.iloc[-1]) if pd.notna(ll20_prev.iloc[-1]) else None
    v_ll10 = float(ll10_prev.iloc[-1]) if pd.notna(ll10_prev.iloc[-1]) else None
    v_hh10 = float(hh10_prev.iloc[-1]) if pd.notna(hh10_prev.iloc[-1]) else None

    regime_up = (v_sma20 is not None and v_sma60 is not None and v_sma20 > v_sma60)
    regime_dn = (v_sma20 is not None and v_sma60 is not None and v_sma20 < v_sma60)
    mom_up = (v_rsi14 is not None and v_rsi14 > 55.0)
    mom_dn = (v_rsi14 is not None and v_rsi14 < 45.0)
    breakout_up = (v_hh20 is not None and last_close > v_hh20)
    breakout_dn = (v_ll20 is not None and last_close < v_ll20)

    base_out: dict[str, Any] = {
        "asof": str(last_idx),
        "close": last_close,
        "levels": {
            "SMA20": v_sma20,
            "SMA60": v_sma60,
            "RSI14": v_rsi14,
            "HH20_prev": v_hh20,
            "LL20_prev": v_ll20,
            "LL10_prev": v_ll10,
            "HH10_prev": v_hh10,
        },
    }

    if regime_up and mom_up and breakout_up:
        out = {
            "signal": "BUY",
            "entry": last_close,
            "stop": v_ll10,
            "checks": {
                "SMA20>SMA60": True,
                "RSI14>55": True,
                "Close>HH20(prev)": True,
            },
        }
        out.update(base_out)
        return out

    if regime_dn and mom_dn and breakout_dn:
        out = {
            "signal": "SELL",
            "entry": last_close,
            "stop": v_hh10,
            "checks": {
                "SMA20<SMA60": True,
                "RSI14<45": True,
                "Close<LL20(prev)": True,
            },
        }
        out.update(base_out)
        return out

    checks = {
        "SMA20>SMA60": bool(regime_up),
        "RSI14>55": bool(mom_up),
        "Close>HH20(prev)": bool(breakout_up),
        "SMA20<SMA60": bool(regime_dn),
        "RSI14<45": bool(mom_dn),
        "Close<LL20(prev)": bool(breakout_dn),
    }
    out = {
        "signal": "HOLD",
        "entry": None,
        "stop": None,
        "checks": checks,
    }
    out.update(base_out)
    return out


@st.cache_data(ttl=900)
def _fetch_close_cached(ticker: str) -> Optional[pd.Series]:
    try:
        df = fetch_history(ticker, period="max")
    except Exception:
        return None
    if df is None or df.empty or "Close" not in df.columns:
        return None
    s = df["Close"].dropna()
    return s if not s.empty else None


def _regime_from_levels(levels: dict[str, Any]) -> str:
    sma20 = _try_float(levels.get("SMA20"))
    sma60 = _try_float(levels.get("SMA60"))
    if sma20 is None or sma60 is None:
        return "UNKNOWN"
    if sma20 > sma60:
        return "UP"
    if sma20 < sma60:
        return "DOWN"
    return "NEUTRAL"


def _recommendation_from_rows(rows: list[dict[str, Any]], ticker: str) -> dict[str, Any]:
    df = pd.DataFrame(rows)
    if df.empty:
        return {"error": "no_rows"}

    df = df.loc[df.get("ticker") == ticker]
    if df.empty:
        return {"error": "ticker_not_found"}

    r = df.iloc[0].to_dict()

    # High-confidence objective: prioritize precision over recall.
    # We rank primarily by breakout precision, then by avg precision(SUBE/BAJA).
    candidates = []

    def _avg(a: Optional[float], b: Optional[float]) -> Optional[float]:
        if a is None or b is None:
            return None
        return (a + b) / 2.0

    tr_ps = _try_float(r.get("precision_sube_test"))
    tr_pb = _try_float(r.get("precision_baja_test"))
    tr_bp = _try_float(r.get("breakout_precision_test"))
    candidates.append(
        {
            "model": "trend_rsi",
            "breakout_precision": tr_bp,
            "avg_precision": _avg(tr_ps, tr_pb),
            "precision_sube": tr_ps,
            "precision_baja": tr_pb,
            "breakout_recall": _try_float(r.get("breakout_recall_test")),
        }
    )

    def _ml_candidate(prefix: str, model_name: str) -> dict[str, Any]:
        ps = _try_float(r.get(f"{prefix}_precision_sube_test"))
        pb = _try_float(r.get(f"{prefix}_precision_baja_test"))
        bp = _try_float(r.get(f"{prefix}_breakout_precision_test"))
        return {
            "model": model_name,
            "breakout_precision": bp,
            "avg_precision": _avg(ps, pb),
            "precision_sube": ps,
            "precision_baja": pb,
            "breakout_recall": _try_float(r.get(f"{prefix}_breakout_recall_test")),
        }

    candidates.append(_ml_candidate("ml_logreg", "ml_logreg"))
    candidates.append(_ml_candidate("ml_hgb", "ml_hgb"))

    usable = [c for c in candidates if c.get("breakout_precision") is not None or c.get("avg_precision") is not None]
    if not usable:
        return {"error": "no_usable_models"}

    best = sorted(
        usable,
        key=lambda x: (
            float(x.get("breakout_precision") or -1.0),
            float(x.get("avg_precision") or -1.0),
        ),
        reverse=True,
    )[0]
    return {
        "best_model": best["model"],
        "breakout_precision": best.get("breakout_precision"),
        "avg_precision": best.get("avg_precision"),
        "breakout_recall": best.get("breakout_recall"),
        "precision_sube": best.get("precision_sube"),
        "precision_baja": best.get("precision_baja"),
        "row": r,
    }


def main() -> None:
    st.set_page_config(page_title="Debate Trading - Auditor", layout="wide")

    st.title("Debate Trading - Auditor")

    db_path = st.sidebar.text_input("SQLite db path", value="db/debate_trading.sqlite")
    store = SqliteRunStore(Path(db_path))

    tab_eval, tab_runs, tab_rec = st.tabs(["Evaluations", "Runs", "Recommendation"])

    with tab_eval:
        st.subheader("Evaluations")
        n = st.number_input("Recent evaluations", min_value=1, max_value=100, value=10)
        evals = store.recent_evaluations(int(n))
        if not evals:
            st.info("No evaluations found.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "created_at_utc": e.created_at_utc,
                        "eval_id": e.eval_id,
                        "eval_name": e.eval_name,
                    }
                    for e in evals
                ]
            )
            st.dataframe(df, width="stretch")

        st.divider()
        eval_id = st.text_input("Load evaluation by eval_id")
        if eval_id:
            e = store.get_evaluation(eval_id.strip())
            if e is None:
                st.error("Evaluation not found")
            else:
                tickers = _load_json(e.tickers_json)
                cfg = _load_json(e.cfg_json)
                split = _load_json(e.split_json)
                metrics = _load_json(e.metrics_json)

                st.write({"eval_id": e.eval_id, "created_at_utc": e.created_at_utc, "eval_name": e.eval_name})
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.write("Tickers")
                    st.write(tickers)
                with col2:
                    st.write("Config")
                    st.write(cfg)
                with col3:
                    st.write("Split")
                    st.write(split)

                rows = None
                if isinstance(metrics, dict):
                    rows = metrics.get("rows")
                    report_paths = metrics.get("report_paths")
                    if report_paths:
                        st.write("Report paths")
                        st.write(report_paths)

                if isinstance(rows, list) and rows:
                    st.write("Summary")
                    st.dataframe(pd.DataFrame(rows), width="stretch")

    with tab_runs:
        st.subheader("Runs")
        n = st.number_input("Recent runs", min_value=1, max_value=100, value=20)
        runs = store.recent_runs(int(n))
        if not runs:
            st.info("No runs found.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "created_at_utc": r.created_at_utc,
                        "run_id": r.run_id,
                        "route": r.route,
                        "ticker": r.ticker,
                        "user_input": r.user_input,
                    }
                    for r in runs
                ]
            )
            st.dataframe(df, width="stretch")

        st.divider()
        run_id = st.text_input("Load run by run_id")
        if run_id:
            r = store.get_run(run_id.strip())
            if r is None:
                st.error("Run not found")
            else:
                st.write({"run_id": r.run_id, "created_at_utc": r.created_at_utc, "route": r.route, "ticker": r.ticker})
                st.write("User input")
                st.code(r.user_input)
                st.write("STDOUT")
                st.code(r.stdout or "")
                if r.stderr:
                    st.write("STDERR")
                    st.code(r.stderr)
                st.write("DATA JSON")
                st.json(_load_json(r.data_json))

    with tab_rec:
        st.subheader("Recommendation")
        st.write(
            "This tab summarizes what the latest evaluation says for each ticker. It does not place trades."
        )

        evals = store.recent_evaluations(1)
        if not evals:
            st.info("No evaluations found. Run evaluate_direction_20d.py with --save-sqlite")
        else:
            latest = evals[0]
            metrics = _load_json(latest.metrics_json)
            rows = metrics.get("rows") if isinstance(metrics, dict) else None
            if not isinstance(rows, list) or not rows:
                st.info("Latest evaluation has no rows saved.")
            else:
                df = pd.DataFrame(rows)
                for c in ["ticker"]:
                    if c in df.columns:
                        df[c] = df[c].astype(str)

                st.subheader("Watchlist")
                w1, w2, w3, w4, w5 = st.columns([1, 1, 1, 1, 2])
                with w1:
                    max_watch = st.number_input("Max tickers", min_value=1, max_value=200, value=30)
                with w2:
                    watch_only_eligible = st.toggle("Only eligible (BIEN)", value=True)
                with w3:
                    scan_signals = st.button("Scan signals", help="Fetches prices and computes signals for the watchlist (can hit Yahoo rate limits).")
                with w4:
                    only_alerts = st.toggle("Only alerts (BUY/SELL)", value=True)
                with w5:
                    refresh_prices = st.button("Refresh prices", help="Clears cached price data for watchlist")
                if refresh_prices:
                    _fetch_close_cached.clear()

                st.caption("By default this shows a lightweight list (no price fetching). Click 'Scan signals' to compute signals/regime, but Yahoo may rate-limit.")

                st.write("Summary (high-confidence focus)")

                def _pick_precision(row: pd.Series) -> Optional[float]:
                    for k in [
                        "ml_hgb_breakout_precision_test",
                        "ml_logreg_breakout_precision_test",
                        "breakout_precision_test",
                    ]:
                        v = _try_float(row.get(k))
                        if v is not None:
                            return v
                    return None

                def _grade_rank(g: str) -> int:
                    if g == "BIEN":
                        return 3
                    if g == "REGULAR":
                        return 2
                    if g == "MAL":
                        return 1
                    return 0

                summary_cols = [
                    "ticker",
                    "n",
                    "ml_hgb_breakout_precision_test",
                    "ml_logreg_breakout_precision_test",
                    "breakout_precision_test",
                    "ml_hgb_breakout_recall_test",
                    "ml_logreg_breakout_recall_test",
                    "breakout_recall_test",
                    "ml_hgb_precision_sube_test",
                    "ml_hgb_precision_baja_test",
                    "ml_logreg_precision_sube_test",
                    "ml_logreg_precision_baja_test",
                    "precision_sube_test",
                    "precision_baja_test",
                ]
                summary_cols = [c for c in summary_cols if c in df.columns]
                df_summary = df.loc[:, summary_cols].copy() if summary_cols else df.copy()

                def _row_grade(row: pd.Series) -> str:
                    p = _pick_precision(row)
                    return _grade(p, good=0.65, ok=0.55)

                df_summary["breakout_precision_pick"] = df.apply(_pick_precision, axis=1)
                df_summary["grade"] = df.apply(_row_grade, axis=1)
                df_summary["grade_rank"] = df_summary["grade"].astype(str).map(_grade_rank)
                df_summary = df_summary.sort_values(
                    by=["grade_rank", "breakout_precision_pick"],
                    ascending=[False, False],
                )

                numeric_cols = [c for c in df_summary.columns if c not in {"ticker", "grade"}]
                for c in numeric_cols:
                    df_summary[c] = pd.to_numeric(df_summary[c], errors="coerce")
                df_summary[numeric_cols] = df_summary[numeric_cols].round(3)

                # Hide helper rank column in the UI.
                if "grade_rank" in df_summary.columns:
                    df_summary = df_summary.drop(columns=["grade_rank"])

                def _style_grade(col: pd.Series) -> list[str]:
                    return [_color_for_grade(str(x)) for x in col]

                sty = df_summary.style
                if "grade" in df_summary.columns:
                    sty = sty.apply(_style_grade, subset=["grade"])
                st.dataframe(sty, width="stretch")

                # --- Watchlist table ---
                wl_df = df_summary.copy()
                if watch_only_eligible and "grade" in wl_df.columns:
                    wl_df = wl_df.loc[wl_df["grade"].astype(str) == "BIEN"].copy()

                grade_map: dict[str, Any] = {}
                pick_map: dict[str, Any] = {}
                if "ticker" in wl_df.columns:
                    if "grade" in wl_df.columns:
                        grade_map = dict(zip(wl_df["ticker"].astype(str), wl_df["grade"]))
                    if "breakout_precision_pick" in wl_df.columns:
                        pick_map = dict(zip(wl_df["ticker"].astype(str), wl_df["breakout_precision_pick"]))
                if "ticker" in wl_df.columns:
                    tickers_wl = wl_df["ticker"].dropna().astype(str).tolist()
                else:
                    tickers_wl = sorted([t for t in df.get("ticker", []).dropna().astype(str).tolist()])

                tickers_wl = tickers_wl[: int(max_watch)]
                base_rows: list[dict[str, Any]] = []
                for t in tickers_wl:
                    base_rows.append(
                        {
                            "ticker": t,
                            "grade": grade_map.get(t),
                            "breakout_precision_pick": _try_float(pick_map.get(t)),
                        }
                    )
                base_table = pd.DataFrame(base_rows)
                if not base_table.empty:
                    for c in ["breakout_precision_pick"]:
                        if c in base_table.columns:
                            base_table[c] = pd.to_numeric(base_table[c], errors="coerce").round(3)
                    st.dataframe(base_table, width="stretch")

                if scan_signals:
                    watch_rows: list[dict[str, Any]] = []
                    prog = st.progress(0)
                    for i, t in enumerate(tickers_wl):
                        close_s = _fetch_close_cached(t)
                        if close_s is None:
                            watch_rows.append({"ticker": t, "signal": "NO_DATA", "regime": "UNKNOWN"})
                            prog.progress(int(((i + 1) / max(1, len(tickers_wl))) * 100))
                            continue
                        sig = _signal_from_prices(close_s)
                        levels = sig.get("levels") if isinstance(sig.get("levels"), dict) else {}
                        watch_rows.append(
                            {
                                "ticker": t,
                                "grade": grade_map.get(t),
                                "breakout_precision_pick": _try_float(pick_map.get(t)),
                                "signal": str(sig.get("signal") or "HOLD"),
                                "regime": _regime_from_levels(levels),
                                "asof": sig.get("asof"),
                                "close": _try_float(sig.get("close")),
                            }
                        )
                        prog.progress(int(((i + 1) / max(1, len(tickers_wl))) * 100))
                    prog.empty()

                    watch_table = pd.DataFrame(watch_rows)
                    if not watch_table.empty:
                        num_cols = ["breakout_precision_pick", "close"]
                        existing_num = [c for c in num_cols if c in watch_table.columns]
                        for c in existing_num:
                            watch_table[c] = pd.to_numeric(watch_table[c], errors="coerce")
                        watch_table[existing_num] = watch_table[existing_num].round(3)
                        watch_table = watch_table.sort_values(by=["signal", "regime", "ticker"], ascending=[True, True, True])

                        if only_alerts and "signal" in watch_table.columns:
                            alerts = watch_table.loc[watch_table["signal"].isin(["BUY", "SELL"])].copy()
                            no_data = watch_table.loc[watch_table["signal"].isin(["NO_DATA"])].copy()
                            st.dataframe(alerts, width="stretch")
                            if not no_data.empty:
                                with st.expander("No data", expanded=False):
                                    st.dataframe(no_data, width="stretch")
                        else:
                            st.dataframe(watch_table, width="stretch")

                tickers = sorted([t for t in df.get("ticker", []).dropna().astype(str).tolist()])
                ticker = st.selectbox("Ticker", options=tickers)

                df_local = df.loc[df["ticker"] == ticker].copy()
                if not df_local.empty:
                    p = _pick_precision(df_local.iloc[0])
                    grade = _grade(p, good=0.65, ok=0.55)
                    st.markdown(f"**Precision (breakout) grade:** `{grade}`")

                st.divider()
                st.subheader("Signal dashboard (Mode A: close)")
                col_a, col_b, col_c = st.columns([2, 1, 1])
                with col_a:
                    st.write("Signal is generated using end-of-day close with deterministic rules (SMA/RSI/HH20/LL20).")
                with col_b:
                    alert_on = st.toggle("Sound alert", value=False)
                with col_c:
                    allow_short = st.toggle("Allow short", value=False)

                eligible = bool(grade == "BIEN")
                if not eligible:
                    st.info("Not eligible by evaluation grade (need BIEN breakout precision). Signal will be shown but not considered tradable.")

                price_df = fetch_history(ticker, period="max")
                if price_df is None or price_df.empty or "Close" not in price_df.columns:
                    st.error("No price data for ticker.")
                else:
                    close = price_df["Close"].dropna()
                    sig = _signal_from_prices(close)
                    signal = str(sig.get("signal") or "HOLD")
                    if (not allow_short) and signal == "SELL":
                        signal = "HOLD"
                    asof = sig.get("asof")
                    entry = sig.get("entry")
                    stop = sig.get("stop")
                    levels = sig.get("levels") if isinstance(sig.get("levels"), dict) else {}
                    hh20 = levels.get("HH20_prev")
                    ll20 = levels.get("LL20_prev")
                    ll10 = levels.get("LL10_prev")
                    hh10 = levels.get("HH10_prev")
                    sma20 = levels.get("SMA20")
                    sma60 = levels.get("SMA60")
                    rsi14 = levels.get("RSI14")

                    left, right = st.columns([1, 2])
                    with left:
                        st.markdown(
                            f"<div style='{_color_for_signal(signal)}'>SIGNAL: {signal}</div>",
                            unsafe_allow_html=True,
                        )
                        st.caption(f"As of: {asof}")
                        st.metric("Close", f"{float(sig.get('close') or 0):.3f}")
                        st.metric("Entry (suggested)", f"{float(entry):.3f}" if entry is not None else "-")
                        st.metric("Stop (suggested)", f"{float(stop):.3f}" if stop is not None else "-")
                        st.caption("Levels")
                        l1, l2 = st.columns(2)
                        with l1:
                            st.metric("HH20(prev)", f"{float(hh20):.3f}" if hh20 is not None else "-")
                            st.metric("LL20(prev)", f"{float(ll20):.3f}" if ll20 is not None else "-")
                            st.metric("RSI14", f"{float(rsi14):.1f}" if rsi14 is not None else "-")
                        with l2:
                            st.metric("LL10(prev)", f"{float(ll10):.3f}" if ll10 is not None else "-")
                            st.metric("HH10(prev)", f"{float(hh10):.3f}" if hh10 is not None else "-")
                            st.metric("SMA20/SMA60", f"{float(sma20):.3f} / {float(sma60):.3f}" if (sma20 is not None and sma60 is not None) else "-")
                        st.caption("Eligible" if eligible else "Not eligible")
                    with right:
                        st.write("Checklist")
                        checks = sig.get("checks") if isinstance(sig.get("checks"), dict) else {}
                        if checks:
                            check_rows = []
                            for k, v in checks.items():
                                check_rows.append({"rule": k, "ok": bool(v)})
                            df_checks = pd.DataFrame(check_rows)
                            def _style_ok(col: pd.Series) -> list[str]:
                                styles = []
                                for x in col:
                                    styles.append("background-color: #C6EFCE; color: #006100;" if bool(x) else "background-color: #FFC7CE; color: #9C0006;")
                                return styles
                            st.dataframe(df_checks.style.apply(_style_ok, subset=["ok"]), width="stretch")
                        else:
                            st.write("-")

                        st.divider()
                        st.write("Copy")
                        copy_text = (
                            f"{ticker} | {signal} | asof={asof} | close={float(sig.get('close') or 0):.3f} | "
                            f"entry={(float(entry)) if entry is not None else None} | stop={(float(stop)) if stop is not None else None} | "
                            f"hh20_prev={(float(hh20)) if hh20 is not None else None} | ll20_prev={(float(ll20)) if ll20 is not None else None}"
                        )
                        st.components.v1.html(
                            f"""
                            <div style='display:flex; gap:10px; align-items:center;'>
                              <button id='copyBtn' style='padding:8px 12px; border-radius:8px; border:1px solid #D1D5DB; background:#FFFFFF; cursor:pointer;'>Copiar señal</button>
                              <span id='copyMsg' style='color:#6B7280; font-size:12px;'></span>
                            </div>
                            <script>
                              const text = {json.dumps(copy_text)};
                              const btn = document.getElementById('copyBtn');
                              const msg = document.getElementById('copyMsg');
                              btn.addEventListener('click', async () => {{
                                try {{
                                  await navigator.clipboard.writeText(text);
                                  msg.textContent = 'Copiado!';
                                  setTimeout(() => msg.textContent = '', 1500);
                                }} catch (e) {{
                                  msg.textContent = 'No se pudo copiar (permisos del navegador)';
                                }}
                              }});
                            </script>
                            """,
                            height=70,
                        )

                    if alert_on and eligible and signal in {"BUY", "SELL"}:
                        prev_key = f"prev_signal::{ticker}"
                        prev = st.session_state.get(prev_key)
                        st.session_state[prev_key] = signal
                        if prev != signal:
                            b64 = _beep_wav_b64(freq_hz=880.0 if signal == "BUY" else 440.0, ms=250)
                            st.components.v1.html(
                                f"""
                                <audio autoplay>
                                  <source src='data:audio/wav;base64,{b64}' type='audio/wav'>
                                </audio>
                                """,
                                height=0,
                            )

                rec = _recommendation_from_rows(rows, ticker)
                if "error" in rec:
                    st.error(str(rec))
                else:
                    c1, c2, c3, c4 = st.columns(4)
                    with c1:
                        st.metric("Best model", rec["best_model"])
                    with c2:
                        ap = rec.get("avg_precision")
                        st.metric("Avg precision (SUBE/BAJA)", f"{ap:.3f}" if ap is not None else "-")
                    with c3:
                        bp = rec.get("breakout_precision")
                        st.metric("Breakout precision", f"{bp:.3f}" if bp is not None else "-")
                    with c4:
                        st.metric(
                            "Precision SUBE/BAJA",
                            f"{(rec.get('precision_sube') or 0):.3f} / {(rec.get('precision_baja') or 0):.3f}",
                        )

                    with st.expander("Show full metrics row", expanded=False):
                        row_df = pd.DataFrame([rec["row"]])
                        def _style_precision(col: pd.Series) -> list[str]:
                            styles = []
                            for x in col:
                                v = _try_float(x)
                                g = _grade(v, good=0.65, ok=0.55)
                                styles.append(_color_for_grade(g))
                            return styles

                        precision_cols = [
                            c
                            for c in row_df.columns
                            if "precision" in c and c.endswith("_test")
                        ]
                        styler = row_df.style
                        for c in precision_cols:
                            styler = styler.apply(_style_precision, subset=[c])
                        st.dataframe(styler, width="stretch")


if __name__ == "__main__":
    main()
