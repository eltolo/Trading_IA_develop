# Debate Trading

Proyecto de trading orientado a validación cuantitativa con **gates** por etapa.

Documento rector:
- `plan_de_vuelo.md`

## Estado actual

- **Fase 0 (auditoría)**: completada (ver `reports/fase0_auditoria.md`).
- **Fase 1 (Backtest P&L)**: en curso.
  - Motor base: `src/debate_trading/backtest/engine.py`
  - Config: `configs/backtest.yaml`
  - Runner: `scripts/run_backtest.py`
- **Datos**: `yfinance` con `auto_adjust=True` por defecto (histórico ajustado para backtest).
- **Persistencia SQLite (auditabilidad)**: `db/debate_trading.sqlite`.

## Requisitos

- Windows + PowerShell
- Miniconda (entorno `trading`)

## Setup (Windows PowerShell / Miniconda)

```powershell
conda activate trading
pip install -r requirements.txt
```

## Ejecutar (CLI)

```powershell
python main.py
```

Ejemplos:

- `precio AAPL`
- `precio GGAL.BA 6mo`
- `grafico BTC-USD 1y`
- `react: analiza el riesgo pais y como afecta a GGAL`

Salida esperada (incluye trazabilidad):

- Se imprime `run_id` por consulta: `[run_id=....]`

## Persistencia (SQLite)

- Archivo: `db/debate_trading.sqlite`
- Tabla: `runs`
- Campos principales:
  - `run_id`, `created_at_utc`, `user_input`, `route`, `ticker`, `stdout`, `stderr`, `data_json`

## Tests

```powershell
python -m pytest -q
```

## Backtest (Fase 1)

### Configuración

- Archivo: `configs/backtest.yaml`
- Incluye:
  - capital inicial
  - slippage
  - sizing (5% equity)
  - stop lookback (LL10/HH10)
  - costos BYMA (comisión + derechos) con bonificación intradiaria

### Ejecutar backtest rápido

Hace requests a `yfinance`.

```powershell
python scripts\run_backtest.py --ticker GGAL.BA --period 5y
```

## Configuración

- Config general: `configs/settings.yaml`
- Config backtest: `configs/backtest.yaml`

## Próximos pasos (roadmap)

- **F1-04**: métricas de P&L (Sharpe, PF, MDD, expectancy, trades).
- **F1-05**: correr backtest sobre universo base (BYMA/USA/crypto) y comparar estrategias.
- **F2**: walk-forward validation.
- **F3**: risk management (portfolio heat / circuit breakers).
- **F4**: paper trading antes de cualquier go-live.
