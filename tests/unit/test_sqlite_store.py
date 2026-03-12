from pathlib import Path

from debate_trading.persistence.sqlite_store import SqliteRunStore


def test_sqlite_store_roundtrip(tmp_path: Path):
    db_path = tmp_path / "runs.sqlite"
    store = SqliteRunStore(db_path)

    run_id = "run-test-1"
    store.save_run(
        run_id=run_id,
        user_input="precio AAPL",
        route="tecnico",
        ticker="AAPL",
        stdout="ok",
        stderr="",
        data={"ticker": "AAPL"},
    )

    loaded = store.get_run(run_id)
    assert loaded is not None
    assert loaded.run_id == run_id
    assert loaded.route == "tecnico"
    assert loaded.ticker == "AAPL"
    assert "AAPL" in loaded.data_json


def test_sqlite_store_evaluation_roundtrip(tmp_path: Path):
    db_path = tmp_path / "runs.sqlite"
    store = SqliteRunStore(db_path)

    eval_id = "eval-test-1"
    store.save_evaluation(
        eval_id=eval_id,
        eval_name="direction_20d",
        tickers=["AAPL", "SPY"],
        cfg={"horizon": 20, "band": 0.05},
        split={"train": {"start": "2019-01-01", "end": "2022-12-31"}},
        metrics={"ok": True, "n": 123},
    )

    loaded = store.get_evaluation(eval_id)
    assert loaded is not None
    assert loaded.eval_id == eval_id
    assert loaded.eval_name == "direction_20d"
    assert "AAPL" in loaded.tickers_json
    assert "horizon" in loaded.cfg_json
    assert "train" in loaded.split_json
    assert "123" in loaded.metrics_json

    recent = store.recent_evaluations(5)
    assert len(recent) >= 1
    assert recent[0].eval_id == eval_id
