# Avances

## 2026-02-21

- Se creó `tickets.json` con un roadmap inicial orientado a **precision-first** y a un sistema multi-agente.

### Decisión de persistencia (obligatoria)

- Elección: **SQLite**

Justificación:
- Se necesita **auditabilidad** para mejorar precisión (misma entrada -> mismo output) y depurar discrepancias.
- Se requiere historial de corridas por `run_id` para:
  - comparar versiones de agentes/estrategias,
  - inspeccionar `inputs`, `outputs`, datos usados y warnings,
  - permitir consultas (por ticker, fecha, horizonte, agente).
- El proyecto apunta a crecimiento (más instrumentos, más métricas), y SQLite habilita índices y consistencia.

Supuestos iniciales (pendientes de confirmación del usuario):
- Universo: MIX (Argentina/USA/crypto)
- Horizonte: swing
- Modo: paper
- Fuente primaria inicial: yfinance
- El rol del LLM: **explicar y orquestar**, no realizar cómputo crítico.

## 2026-02-23

### Decision estrategica: priorizar backtest de P&L sobre mejoras cosmeticas

- Se creo `plan_de_vuelo.md` con 6 fases y gates cuantitativos.
- **Diagnostico**: el sistema tiene metricas de clasificacion (precision, recall) pero NO tiene backtest de P&L real (entrada, salida, comisiones, drawdown).
- **Accion**: pausar mejoras de UI, MLP y LLM hasta tener evidencia de rentabilidad.
- **Fase inmediata**: Fase 0 (auditoria) → Fase 1 (motor de backtest de P&L).
- **Umbrales minimos**: Sharpe > 0.5, Profit Factor > 1.3, Max Drawdown < 15%.
- **Paper trading**: minimo 4 semanas antes de operar con dinero real.
- Tickets actualizados en todo_list con IDs F0-xx a F5-xx.

## 2026-03-11

### Cache de historico para minimizar yfinance

- Se implemento `fetch_history` con cache CSV compartido y TTL unico de 24h.
- Cache en `outputs/datos/` con naming `TICKER_PERIOD_adj.csv` (auto_adjust=True).
- Fallback a cache stale si yfinance falla.
- Normalizacion de MultiIndex de yfinance para columnas `Open/High/Low/Close/Volume`.

### Backtest validado

- Se ejecuto `scripts/run_backtest.py --ticker SPY --period 5y` con cache activo.
- Resultado: trades=11, equity_end=100493.84, sharpe=0.120, profit_factor=1.345, mdd=-1.51.

### Linea base y estrategias (SPY 5y)

- Se agrego linea base buy&hold a `scripts/run_backtest.py` y `scripts/run_backtest_universe.py`.
- Se agregaron estrategias `breakout`, `trend`, `trend_vol` y `trend_rsi` (long-only para las dos ultimas).
- Resultados SPY 5y (buy&hold = +84.34%):
  - breakout: equity_end=100493.84, sharpe=0.120, mdd=-1.51, expectancy=56.05.
  - trend: equity_end=99352.44, sharpe=-0.150, mdd=-2.68, expectancy=-103.12.
  - trend_vol: equity_end=100446.09, sharpe=0.150, mdd=-2.12, expectancy=-21.10.
  - trend_rsi: equity_end=98509.61, sharpe=-0.631, mdd=-1.67, expectancy=-49.68.
- Conclusion: ninguna supera buy&hold ni en retorno ni en ratio riesgo/retorno; trend_vol mejora levemente Sharpe pero sigue con retorno flat.

### Estrategias adicionales (SPY 5y)

- Se agregaron `sma_cross`, `trend_filter` y `trend_mom` (long-only).
- Resultados SPY 5y:
  - sma_cross: equity_end=99752.90, sharpe=-0.057, mdd=-2.65, expectancy=-31.12.
  - trend_filter: equity_end=100208.35, sharpe=0.071, mdd=-2.35, expectancy=-33.03.
  - trend_mom: equity_end=101605.60, sharpe=0.593, mdd=-0.92, expectancy=87.11.
- Conclusion: `trend_mom` mejora notablemente el perfil drawdown/Sharpe, pero sigue muy por debajo de buy&hold en retorno absoluto.

### Variantes momentum (SPY 5y)

- `trend_mom_6_1` (6m-1m): equity_end=99298.63, sharpe=-0.240, mdd=-2.52, expectancy=-44.65.
- `trend_mom_12_3` (12m-3m): equity_end=99531.95, sharpe=-0.164, mdd=-2.25, expectancy=-26.21.
- `trend_mom_vol_25`: equity_end=101587.70, sharpe=0.589, mdd=-0.92, expectancy=85.14.
- `trend_mom_vol_30`: equity_end=101605.60, sharpe=0.593, mdd=-0.92, expectancy=87.11.
- Conclusion: el filtro de volatilidad no cambia la tendencia base (resultado casi igual); las variantes 6m/12m-3m empeoran frente a 12m-1m.

### Motor backtest (evolucion)

- Se extendio el motor con:
  - `allow_short` configurable.
  - Stop ATR opcional (`use_atr_stop`, `atr_window`, `atr_mult`).
  - Vol targeting opcional (`use_vol_target`, `target_vol_annual`, `vol_window`, min/max position pct).

### Momentum con ATR / vol targeting (SPY 5y)

- trend_mom_atr: equity_end=101660.82, sharpe=0.615, mdd=-0.92, expectancy=104.85.
- trend_mom_voltarget: equity_end=102820.62, sharpe=0.589, mdd=-1.52, expectancy=161.68.
- trend_mom_atr_voltarget: equity_end=102932.76, sharpe=0.615, mdd=-1.52, expectancy=195.72.
- Conclusion: mejoras en Sharpe y drawdown respecto a buy&hold, pero el retorno absoluto sigue muy lejos; el mejor perfil es `trend_mom_atr_voltarget`.

### Random buy + trailing stop (SPY 5y)

- Estrategia: compra aleatoria cada 20 barras (prob=0.5) y sale solo por trailing stop 5%.
- Config: position_size_pct=100, trailing_stop_pct=0.05.
- Resultado: equity_end=86753.81, sharpe=-0.196, mdd=-22.86, expectancy=-735.90.
- Conclusion: no compite; drawdown muy alto y retorno negativo. La aleatoriedad sin sesgo no agrega valor.

### Regimen + momentum (SPY 5y)

- dual_mom (SMA200 + momentum 12m-1m > 2%): equity_end=102084.76, sharpe=0.779, mdd=-0.87, expectancy=198.60.
- regime_cash (SMA50>SMA200): equity_end=99752.90, sharpe=-0.057, mdd=-2.65, expectancy=-31.12.
- Conclusion: dual_mom mejora el perfil riesgo/retorno con drawdown bajo, pero sigue lejos en retorno absoluto; regime_cash no aporta.

### Dual momentum variants (SPY 5y)

- dual_mom_1pct: equity_end=101695.48, sharpe=0.627, mdd=-0.87, expectancy=100.72.
- dual_mom_3pct: equity_end=101885.76, sharpe=0.713, mdd=-0.88, expectancy=182.64.
- dual_mom_voltarget: equity_end=103594.49, sharpe=0.774, mdd=-1.43, expectancy=373.96.
- Conclusion: el mejor perfil hasta ahora es dual_mom_voltarget, mejora retorno relativo sin disparar drawdown; sigue lejos de buy&hold.

### Dual momentum adaptativo (SPY 5y)

- dual_mom_adapt (z>0): equity_end=99176.25, sharpe=-0.391, mdd=-2.19, expectancy=-27.87.
- dual_mom_adapt_z1 (z>1): equity_end=100750.97, sharpe=0.425, mdd=-0.58, expectancy=113.57.
- Conclusion: el z-score adaptativo empeora salvo con threshold alto; sigue por debajo de dual_mom_voltarget.

### Dual momentum + stops/vol targeting (SPY 5y)

- dual_mom_atr: equity_end=102028.01, sharpe=0.755, mdd=-0.87, expectancy=189.23.
- dual_mom_atr_voltarget: equity_end=103471.57, sharpe=0.745, mdd=-1.43, expectancy=353.74.
- dual_mom_voltarget_aggr: equity_end=104316.89, sharpe=0.776, mdd=-1.70, expectancy=448.16.
- Conclusion: aumentar el vol target y cap mejora retorno manteniendo drawdown razonable; el mejor hasta ahora es dual_mom_voltarget_aggr.

### Dual momentum boost (SPY 5y)

- dual_mom_5pct: equity_end=101790.91, sharpe=0.678, mdd=-0.94.
- dual_mom_voltarget_boost50: equity_end=104924.32, sharpe=0.755, mdd=-2.02.
- dual_mom_voltarget_boost70: equity_end=105715.32, sharpe=0.770, mdd=-2.24.
- dual_mom_voltarget_boost100: equity_end=107206.20, sharpe=0.781, mdd=-2.77.
- dual_mom_voltarget_boost150: equity_end=104565.73, sharpe=0.338, mdd=-4.49.
- dual_mom_voltarget_boost200: equity_end=105364.45, sharpe=0.339, mdd=-5.25.
- Conclusion: boost100 sigue siendo el mejor balance; boost150/200 aumenta exposicion y empeora el perfil.

### Dual momentum slow MA (SPY 5y)

- dual_mom_slow150: equity_end=101878.07, sharpe=0.727, mdd=-0.73.
- dual_mom_slow250: equity_end=100950.93, sharpe=0.323, mdd=-1.60.
- dual_mom_voltarget_boost100_slow150: equity_end=106226.18, sharpe=0.708, mdd=-3.03.
- dual_mom_voltarget_boost100_slow250: equity_end=104323.26, sharpe=0.440, mdd=-4.57.
- Conclusion: slow150 mantiene buen Sharpe con bajo MDD; al combinar con boost100 sube retorno pero sube drawdown.

### Dual momentum slope (SPY 5y)

- dual_mom_slope: equity_end=102084.76, sharpe=0.779, mdd=-0.87.
- dual_mom_slope_voltarget: equity_end=103594.49, sharpe=0.774, mdd=-1.43.
- Conclusion: el filtro de pendiente no mejora; replica dual_mom y dual_mom_voltarget.

### Dual momentum vol spike / drawdown guard (SPY 5y)

- dual_mom_volspike: equity_end=100483.59, sharpe=0.199, mdd=-1.56.
- dual_mom_volspike_voltarget: equity_end=100752.82, sharpe=0.185, mdd=-2.63.
- dual_mom_dd8: equity_end=101680.32, sharpe=0.672, mdd=-0.74.
- dual_mom_dd10: equity_end=102084.76, sharpe=0.779, mdd=-0.87.
- Conclusion: el filtro de vol-spike empeora; el guardado por DD aporta leve control pero no supera dual_mom base.

### Estrategias de rango / compresion (SPY 5y)

- range_meanrev: equity_end=86548.96, sharpe=-3.763, mdd=-13.50.
- range_meanrev_tight: equity_end=84244.27, sharpe=-4.126, mdd=-15.76.
- vol_compression_breakout: equity_end=100706.15, sharpe=0.441, mdd=-0.47.
- Conclusion: mean-reversion no funciona con estos costos; compresion->breakout es estable pero retorno bajo.

### Estrategias innovadoras costo/volumen (SPY 5y)

- cost_aware_mom: equity_end=101194.53, sharpe=0.442, mdd=-1.65.
- vol_breakout_volume: equity_end=100738.75, sharpe=0.605, mdd=-0.41.
- Conclusion: filtrar por costo esperado evita entradas de baja ventaja; breakout con volumen es estable pero con retorno bajo.

### Tabla comparativa (SPY 5y, config default)

| strategy                    |   equity_end |   sharpe |   max_drawdown_pct |   exposure_avg |   exposure_max |
|:----------------------------|-------------:|---------:|-------------------:|---------------:|---------------:|
| breakout                    |   100493.837 |    0.120 |             -1.511 |          0.050 |          0.067 |
| trend                       |    99352.444 |   -0.150 |             -2.676 |          0.045 |          0.069 |
| trend_vol                   |   100446.095 |    0.150 |             -2.122 |          0.036 |          0.071 |
| trend_rsi                   |    98509.608 |   -0.631 |             -1.672 |          0.027 |          0.060 |
| sma_cross                   |    99752.904 |   -0.057 |             -2.654 |          0.038 |          0.079 |
| trend_filter                |   100208.348 |    0.071 |             -2.354 |          0.036 |          0.071 |
| trend_mom                   |   101605.602 |    0.593 |             -0.925 |          0.032 |          0.071 |
| trend_mom_6_1               |    99298.628 |   -0.240 |             -2.515 |          0.032 |          0.067 |
| trend_mom_12_3              |    99531.951 |   -0.164 |             -2.246 |          0.030 |          0.071 |
| trend_mom_vol_25            |   101587.697 |    0.589 |             -0.925 |          0.031 |          0.071 |
| trend_mom_vol_30            |   101605.602 |    0.593 |             -0.925 |          0.032 |          0.071 |
| trend_mom_atr               |   101660.825 |    0.615 |             -0.925 |          0.032 |          0.071 |
| trend_mom_voltarget         |   102820.624 |    0.589 |             -1.525 |          0.055 |          0.125 |
| trend_mom_atr_voltarget     |   102932.763 |    0.615 |             -1.525 |          0.055 |          0.125 |
| random_trail                |    99384.189 |   -0.211 |             -1.291 |          0.031 |          0.057 |
| dual_mom                    |   102084.761 |    0.779 |             -0.868 |          0.031 |          0.071 |
| regime_cash                 |    99752.904 |   -0.057 |             -2.654 |          0.038 |          0.079 |
| dual_mom_1pct               |   101695.476 |    0.627 |             -0.868 |          0.031 |          0.071 |
| dual_mom_3pct               |   101885.758 |    0.713 |             -0.881 |          0.031 |          0.071 |
| dual_mom_voltarget          |   103594.485 |    0.774 |             -1.430 |          0.054 |          0.125 |
| dual_mom_adapt              |    99176.254 |   -0.391 |             -2.188 |          0.020 |          0.065 |
| dual_mom_adapt_z1           |   100750.974 |    0.425 |             -0.584 |          0.017 |          0.064 |
| dual_mom_atr                |   102028.012 |    0.755 |             -0.868 |          0.031 |          0.071 |
| dual_mom_atr_voltarget      |   103471.572 |    0.745 |             -1.430 |          0.054 |          0.125 |
| dual_mom_voltarget_aggr     |   104316.894 |    0.776 |             -1.704 |          0.064 |          0.149 |
| dual_mom_5pct               |   101790.911 |    0.678 |             -0.945 |          0.031 |          0.071 |
| dual_mom_voltarget_boost50  |   104924.316 |    0.755 |             -2.021 |          0.075 |          0.172 |
| dual_mom_voltarget_boost70  |   105715.323 |    0.770 |             -2.243 |          0.086 |          0.195 |
| dual_mom_voltarget_boost100 |   107206.199 |    0.781 |             -2.765 |          0.106 |          0.240 |
| dual_mom_voltarget_boost150 |   107946.009 |    0.785 |             -3.022 |          0.116 |          0.263 |
| dual_mom_voltarget_boost200 |   109405.459 |    0.788 |             -3.526 |          0.136 |          0.306 |
| dual_mom_slow150                    |   101878.067 |    0.727 |             -0.726 |          0.030 |          0.070 |
| dual_mom_slow250                    |   100950.928 |    0.323 |             -1.599 |          0.033 |          0.073 |
| dual_mom_voltarget_boost100_slow150 |   106226.176 |    0.708 |             -3.027 |          0.102 |          0.233 |
| dual_mom_voltarget_boost100_slow250 |   104323.263 |    0.440 |             -4.573 |          0.111 |          0.251 |
| dual_mom_slope                      |   102084.761 |    0.779 |             -0.868 |          0.031 |          0.071 |
| dual_mom_slope_voltarget            |   103594.485 |    0.774 |             -1.430 |          0.054 |          0.125 |
| dual_mom_volspike                   |   100483.591 |    0.199 |             -1.561 |          0.027 |          0.061 |
| dual_mom_volspike_voltarget         |   100752.823 |    0.185 |             -2.627 |          0.045 |          0.113 |
| dual_mom_dd8                        |   101680.319 |    0.672 |             -0.740 |          0.030 |          0.065 |
| dual_mom_dd10                       |   102084.761 |    0.779 |             -0.868 |          0.031 |          0.071 |
| range_meanrev                       |    86548.960 |   -3.763 |            -13.495 |          0.011 |          0.055 |
| range_meanrev_tight                 |    84244.271 |   -4.126 |            -15.756 |          0.013 |          0.055 |
| vol_compression_breakout            |   100706.154 |    0.441 |             -0.468 |          0.014 |          0.055 |
| cost_aware_mom                      |   101194.528 |    0.442 |             -1.651 |          0.030 |          0.070 |
| vol_breakout_volume                 |   100738.750 |    0.605 |             -0.408 |          0.009 |          0.055 |

### Ultimo hito y como retomar

- Ultimo hito: se agregaron estrategias costo/volumen y se regenero la tabla con exposure. CSV actual en `reports/backtest_metrics_spy_5y.csv`.
- Para regenerar tabla: `python scripts/collect_backtest_metrics.py --ticker SPY --period 5y --out reports/backtest_metrics_spy_5y.csv`.
- Para probar una estrategia puntual: `python scripts/run_backtest.py --ticker SPY --period 5y --strategy <strategy>`.

### Reglas de investigacion y experimentos

- Se formalizaron reglas: hipotesis falsable + justificacion economica, IS/OOS/WF obligatorio, costos/slippage/rollover siempre incluidos.
- Se agrego `experiments/hypothesis_template.yaml` y `experiments/README.md`.
- Nuevo runner `scripts/run_experiment.py` para generar reportes IS/OOS/WF con costos y rollover.

### Estabilidad por periodo (SPY)

- Se generaron tablas para 1y/3y/5y/10y: `reports/backtest_metrics_spy_1y.csv`, `reports/backtest_metrics_spy_3y.csv`, `reports/backtest_metrics_spy_5y.csv`, `reports/backtest_metrics_spy_10y.csv`.
- 1y: muchas estrategias quedan planas (sin trades) por ventanas largas; comparaciones no son concluyentes.
- 3y: rendimiento bajo y similares; pocas estrategias sobresalen, MDD contenido.
- 5y: mejores perfiles riesgo/retorno en dual_mom + vol targeting (boost100/150/200) con MDD 2.8–3.5%.
- 10y: vol targeting agresivo sube drawdown; estrategias simples (trend_filter, dual_mom_atr) mantienen Sharpe moderado y MDD 2–3%.
