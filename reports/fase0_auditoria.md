# Fase 0 — Auditoria (Debate Trading)

Fecha: 2026-02-23

## Alcance
Esta auditoria cubre:
- Modelos/estrategias existentes y donde viven en el repo.
- Features y labels (riesgo de leakage).
- Fuente de datos y riesgos de calidad.
- Evidencia disponible (reports) y limitaciones.

---

## 1) Inventario de componentes existentes

### 1.1 Fuente de datos (precio)
- Archivo: `src/debate_trading/utils/technical_engine.py`
- Funcion: `fetch_history(ticker, period)`
- Implementacion: `yfinance.download(..., auto_adjust=False)`

**Riesgos**
- `auto_adjust=False` implica precios no ajustados por splits/dividendos.
  - Para acciones con splits esto puede romper retornos/indicadores.
  - Esto es un potencial **bloqueante de validez** si el universo incluye acciones con eventos corporativos.
- yfinance tiene rate limits intermitentes.

### 1.2 Engine de features + dataset (clasificacion)
- Archivo: `src/debate_trading/evaluation/direction_20d.py`
- Features: `build_features_from_close(close)`
  - `ret_1d`, `ret_5d`, `ret_20d`
  - `sma_ratio` (SMA20/SMA60 - 1)
  - `rsi` (RSI14 normalizado /100)
  - `vol_20d` (std rolling 20d de retornos)
  - `price_z_20` (zscore vs media/std 20)
- Label: `future_return(close, horizon)` y `label_direction_20d(r_fwd, band_pct)`
  - Clases: `SUBE`, `BAJA`, `RANGO`

### 1.3 Baselines (clasificacion)
- `predict_baseline_always_range`
- `predict_baseline_momentum` (SMA fast vs slow)
- `predict_trend_rsi` (SMA + RSI thresholds)
- `grid_search_trend_rsi` para calibrar parametros en ventana train.

### 1.4 Modelos ML (clasificacion)
- Script: `scripts/evaluate_direction_20d.py`
- Modelos:
  - `LogisticRegression` (con `StandardScaler`, `SimpleImputer`, `class_weight="balanced"`)
  - `HistGradientBoostingClassifier` (con `SimpleImputer`)

### 1.5 Señales deterministicas (operacional / dashboard)
- Archivo: `scripts/gui_streamlit.py`
- Funcion: `_signal_from_prices(close)`
- Reglas (modo close-to-close, EOD):
  - BUY si `SMA20>SMA60` y `RSI14>55` y `Close > HH20_prev`
  - SELL si `SMA20<SMA60` y `RSI14<45` y `Close < LL20_prev`
  - STOP sugerido:
    - BUY: `LL10_prev`
    - SELL: `HH10_prev`
- Niveles calculados correctamente con `shift(1)` en HH/LL para evitar lookahead intrabar.

### 1.6 Persistencia
- Archivo: `src/debate_trading/persistence/sqlite_store.py`
- Tablas:
  - `runs` (corridas CLI)
  - `evaluations` (evaluaciones direction_20d)

---

## 2) Revisión de leakage (dato futuro entrando en features)

### Resultado
**No se detecta leakage obvio** en `build_features_from_close`.
- Todas las features dependen de rolling/ewm sobre el pasado y el valor actual `close[t]`.
- El label se calcula con `shift(-horizon)` y luego se hace `dropna()` al juntar X/Y.

### Nota importante (definicion de “momento de decision”)
La implementacion asume una decision EOD (al cierre):
- Feature en `t` usa `close[t]`.
- Label usa retorno `close[t+h]/close[t]-1`.
Esto es coherente si el trade se ejecuta al cierre o al open siguiente con slippage (a definir en Fase 1).

---

## 3) Evidencia disponible (reports) y lectura rapida

Existe evidencia de ejecucion previa del script de evaluacion:
- `reports/eval_direction_20d_20260223_001052.csv`
- `reports/eval_direction_20d_20260223_001052.json`

### Observaciones (muestra BYMA)
En el CSV hay tickers BYMA (ejemplos): `GGAL.BA`, `YPFD.BA`, `PAMP.BA`, etc.

Patrones que se repiten:
- Distribucion de labels (h=20, band=5%):
  - `SUBE` suele estar ~0.44 a 0.55
  - `BAJA` suele estar ~0.18 a 0.29
  - `RANGO` ~0.23 a 0.36
- Baseline `always_range` sirve solo como referencia (accuracy ~ pct_rango).
- `trend_rsi`:
  - Accuracy test alrededor de ~0.25 a 0.42 segun ticker.
  - Recall `BAJA` puede ser muy bajo (incluso cercano a 0 en algunos casos).
- ML (HGB/LogReg):
  - Métrica de “breakout” (pred != RANGO) suele dar precision relativamente alta (~0.70-0.84), pero esto NO es P&L.

**Diagnostico**: hoy el stack es bueno para investigacion de clasificacion, pero todavia no responde la pregunta clave: **“gana plata neto de costos?”**

---

## 4) Riesgos / bloqueantes detectados

### 4.1 Precios no ajustados (alto impacto)
`fetch_history` usa `auto_adjust=False`. Esto puede distorsionar retornos e indicadores.
- Impacto: puede falsear labels, features y backtest.
- Accion recomendada (Fase 1/0.5): decidir politica de precios: `Adj Close` o `auto_adjust=True`.

### 4.2 Rate limits / robustez
yfinance rate limits ya aparecieron en GUI. Para backtests/walk-forward:
- Se necesita caching local o snapshots guardados (CSV/Parquet/SQLite).

#### Observacion adicional: fallos intermitentes de descarga
Durante el chequeo de integridad, `QQQ` fallo en una descarga (respuesta invalida de yfinance), lo que confirma que la integracion necesita tolerancia a fallos.

### 4.3 Metricas actuales no son operacionales
Precision/recall de “breakout” no implican rentabilidad.
- Falta: definicion exacta de entrada/salida, stop, sizing, comisiones, slippage.

---

## 5) Recomendacion inmediata (salida de Fase 0)

### Decision
Fase 0 queda **aprobada**: hay inventario, no hay leakage obvio, y hay evidencia de ejecuciones previas.

### Proximo paso (Fase 1)
Construir el motor de backtest de P&L y fijar parametros realistas:
- Precio ajustado vs no ajustado (decision obligatoria).
- Definicion de ejecucion:
  - Opcion A: entrar al close del dia de señal (idealizado).
  - Opcion B: entrar al open siguiente + slippage (mas realista).

### Integridad de datos (gaps y saltos tipo split)
Chequeo rapido (calendario) sobre tickers ejemplo `SPY`, `AAPL`, `MSFT`, `BTC-USD` y muestra BYMA (`GGAL.BA`, `YPFD.BA`, `PAMP.BA`):
- Acciones (USA/BYMA) muestran `max_gap_days` tipico ~7 dias y muchos gaps >3 dias (weekends/feriados), lo esperable.
- BTC tiende a no tener gaps (trade 24/7).
- Se detectaron multiples "saltos" grandes (heuristica `|logret| > 0.35`) compatibles con splits/eventos:
  - `AAPL`, `MSFT` tienen al menos 1 salto.
  - BYMA (`GGAL.BA`, `PAMP.BA`) muestran varios saltos.

Implicancia:
- Refuerza el riesgo 4.1: **precios no ajustados** pueden distorsionar retornos e indicadores.

Accion tomada (robustez minima):
- Se endurecio `fetch_history()` para capturar excepciones de yfinance y devolver `DataFrame` vacio en fallos.

---

## 6) “Possible errors and how to validate them”

- Error: usar precios no ajustados en activos con splits.
  - Validacion: comparar `Close` vs `Adj Close` en un ticker con split conocido.
- Error: pocos trades → PF/Sharpe engañosos.
  - Validacion: exigir `total_trades > 30` (gate ya definido).
- Error: yfinance devuelve gaps o NaNs.
  - Validacion: reporte de gaps por ticker y conteo de NaNs antes de entrenar/backtest.
