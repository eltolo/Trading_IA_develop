
# Plan de Vuelo — Debate Trading

> Fecha de creacion: 2026-02-23
> Objetivo: convertir el sistema de clasificacion actual en un sistema operable
> con dinero real, con evidencia estadistica y gestion de riesgo.
>
> Regla de oro: **no se agrega complejidad hasta que lo basico este validado con P&L.**

---

## Directrices v2026 — Robust Quantitative Trading System Development

> Nota: estas directrices se usan como **Target operativo (go-live)**.
> Los **gates por fase** definidos mas abajo se mantienen como **minimo para avanzar**
> (para no descartar prematuramente un sistema que aun esta en iteracion).

### 1. Objective

Establish a high-performance framework to develop, validate, and deploy automated trading strategies. The goal is to minimize overfitting probability (70-80% reduction) and ensure a sustainable net edge of 0.03–0.07 per trade after real friction costs, maintaining a 75-85% confidence level over 10-year datasets.

### 2. Core Operational Constraints (The "Kill" Metrics)

Any strategy failing to meet these post-cost benchmarks during validation must be discarded:

- Sharpe Ratio (Rolling 12m): ≥ 0.9 – 1.2
- Calmar Ratio: ≥ 0.5 – 0.8
- Profit Factor: ≥ 1.5 – 1.8
- Max Drawdown (Historical & Monte Carlo 95%): ≤ 25%
- Out-of-Sample (OOS) Degradation: ≤ 25% vs. In-Sample performance.
- Net Edge per Trade: ≥ 0.03 (Minimum sustainable threshold).
- Win Rate: 52–60% with an average R:R of 1:1.5 – 1:2.0.

### 3. Mandatory Development Pipeline

#### A. Data & Validation

- Dataset: Minimum 10 years of historical data (or total available if less).
- Split Logic: 60% In-Sample (IS), 20% Validation, 20% Out-of-Sample (OOS) chronological.
- Walk-Forward Analysis: Mandatory rolling windows (6–12 months) with 8–12 iterations minimum.
- Monte Carlo Simulation: 5,000–10,000 reshuffles/simulations. Worst 5% tail drawdown must be ≤ 3x historical MaxDD.

#### B. Signal & Complexity Control

- Feature Engineering: Limit to 3–5 predictive features. Use Lasso or Boruta for selection.
- Penalization: Evaluate via AIC < –150 or equivalent BIC to penalize parameter bloating.
- Regime Detection: Implement HMM (Hidden Markov Models) or MS-GARCH. Minimum classification accuracy: 65%. Reduce exposure by 50% or stop trading during High Volatility (HV) regimes if not specifically designed for them.

#### C. Execution & Costs

- Friction Modeling: Mandatory inclusion of Slippage (0.1–0.5%), Commissions (0.02–0.1%), and Funding Rates (for perpetuals).
- Sizing: Volatility Targeting (8–12% annualized) + Fractional Kelly Criterion (0.25–0.50).

### 4. The 20 Fundamental Principles

- Survival First: Prioritize Ruin Probability (<3%) over CAGR. Use VaR-based stops.
- Statistical Edge: Only trade distributions, never "narratives" or "news" without backtesting.
- Risk Modeling: Quantify tail risks before estimating returns.
- Robustness > Optimization: Stability across parameter ranges is superior to peak performance at a single point.
- Mandatory Walk-Forward: Test against the "future" to detect curve-fitting.
- Complexity Penalty: Every added parameter must significantly lower AIC/BIC.
- Regimes Exist: Adapt logic to market state changes (Trend vs. Mean Reversion).
- Selectivity: Edge is found in filtration. Inaction is often the best trade.
- Dynamic Sizing: Position size is the primary lever for risk control, not the entry signal.
- Cost Realism: Friction destroys high-frequency "alpha." Model it aggressively.
- Multi-Metric Validation: Never rely solely on Sharpe; check Calmar and Profit Factor.
- Monte Carlo Required: Reorder trades to find the "Hidden Drawdown."
- Data Leakage Prevention: Ensure zero "look-ahead" bias in indicators and signals.
- Positive Expectancy: A small, consistent win rate is enough for compounding.
- Permanent Uncertainty: Treat every model as potentially broken. Monitor performance daily.
- Inaction is a Decision: Filter regimes where the edge disappears.
- Validation > Creativity: A boring, validated strategy beats a creative, unproven one.
- Time-Tested Edge: Look for factors that have survived multiple cycles (2018-2025).
- Ruin Awareness: Always calculate the probability of total capital loss.
- Hyper-Competitive Context: Assume the market is efficient; look for subtle micro-inefficiencies (e.g., Basis Trading or Order Flow anomalies).

### 5. Monitoring & Maintenance (Monthly KPIs)

- Alert: Deactivate strategy if Sharpe (Rolling 6m) < 0.4 or Drawdown > 30%.
- Regime Accuracy: Must maintain >65% backtest/live alignment.
- Inactivity: Expect 55–75% of days to be inactive (High selectivity).

### 6. Technical Implementation Snippets (Logic)

- Kelly Sizing: (Edge / Variance) * 0.4
- Stop Loss: min(0.025, VaR_95 * 1.2)
- Expectancy: (Win_Rate * Avg_Win) - (Loss_Rate * Avg_Loss)

### Directriz de instrumento — Bitcoin operable via IBIT

- Bitcoin: se opera via **`IBIT`**.
- `BTC-USD`: solo como benchmark/subyacente 24/7 para analisis y filtros, no como instrumento de ejecucion.

## Resumen de fases

| Fase | Nombre                        | Duracion est. | Gate (go/no-go)                        |
|------|-------------------------------|---------------|----------------------------------------|
| 0    | Auditoria del estado actual   | 1-2 dias      | Inventario completo, sin bloqueantes   |
| 1    | Motor de backtest de P&L      | 5-7 dias      | Sharpe > 0.5, PF > 1.3, MDD < 15%     |
| 2    | Walk-forward validation       | 3-4 dias      | >60% ventanas rentables                |
| 3    | Risk management               | 2-3 dias      | Reglas de sizing codificadas y testeadas |
| 4    | Paper trading (simulacion)    | 4-8 semanas   | Correlacion senales vs realidad > 70%  |
| 5    | Decision go-live              | 1 dia         | Todos los gates anteriores aprobados   |
| 6    | Mejoras opcionales (MLP, etc) | continuo      | Solo si fases 0-5 pasan               |

---

## Fase 0 — Auditoria del estado actual (1-2 dias)

### Objetivo
Saber exactamente que tenemos, que funciona, que falta.

### Tareas

| ID     | Tarea                                                       | Criterio de aceptacion                              |
|--------|-------------------------------------------------------------|-----------------------------------------------------|
| F0-01  | Inventariar modelos existentes (HGB, LogReg, trend_rsi, momentum) | Lista con metricas actuales por ticker (del ultimo CSV) |
| F0-02  | Verificar que evaluate_direction_20d.py corre sin errores   | Correr con 5 tickers default, guardar output         |
| F0-03  | Listar features disponibles en build_features_from_close    | Tabla: feature, formula, ventana, posible leakage    |
| F0-04  | Verificar integridad de datos historicos (huecos, splits)   | Reporte de gaps por ticker                           |
| F0-05  | Documentar reglas de senales actuales (_signal_from_prices)  | Tabla con condiciones BUY/SELL/HOLD                  |

### Gate
- Inventario completo en `reports/fase0_auditoria.md`
- Cero leakage detectado en features
- Si hay leakage: corregir antes de avanzar

---

## Fase 1 — Motor de backtest de P&L (5-7 dias)

### Objetivo
Simular operaciones reales: entrada, stop-loss, take-profit, comisiones.
Responder: **si hubiera seguido estas senales, cuanto habria ganado o perdido?**

### Tareas

| ID     | Tarea                                                       | Criterio de aceptacion                              |
|--------|-------------------------------------------------------------|-----------------------------------------------------|
| F1-01  | Crear `src/debate_trading/backtest/engine.py`               | Clase Backtest con interfaz clara                    |
| F1-02  | Implementar logica de entrada/salida por senales            | Entrada en close del dia de senal, salida en stop/target/senal contraria |
| F1-03  | Parametros configurables: comision, slippage, capital       | YAML en configs/backtest.yaml                        |
| F1-04  | Calcular metricas de P&L                                    | Ver tabla de metricas abajo                          |
| F1-05  | Correr backtest con senales deterministas (Mode A)          | Para cada ticker del universo default                |
| F1-06  | Correr backtest con senales ML (HGB predict)                | Comparar vs deterministas                            |
| F1-07  | Guardar resultados en SQLite (tabla backtests)              | Schema definido, queryable                           |
| F1-08  | Tests unitarios del motor                                   | pytest green, edge cases cubiertos                   |

### Metricas de P&L a calcular (dos niveles de exigencia)

| Metrica                 | Formula / Descripcion                                    | Gate minimo (no descartar) | Target operativo (go-live) |
|-------------------------|----------------------------------------------------------|----------------------------|----------------------------|
| Total return (%)        | (equity_final / equity_inicial) - 1                      | > 0% (neto)                | > 10% anualizado           |
| Annualized return (%)   | ((1 + total_return) ^ (252/n_days)) - 1                  | > 3%                       | > 10%                      |
| Sharpe ratio            | mean(daily_returns) / std(daily_returns) * sqrt(252)     | **> 0.5**                  | **> 1.0**                  |
| Profit factor           | sum(winning_trades) / abs(sum(losing_trades))            | **> 1.3**                  | **> 1.8**                  |
| Max drawdown (%)        | max peak-to-trough de la equity curve                    | **< 15%**                  | **< 10%** (*)              |
| Win rate (%)            | trades ganadores / total trades                          | > 35% (**)                 | > 45% (**)                 |
| Avg win / avg loss      | ratio promedio ganancia vs perdida                       | > 1.5                      | **> 2.0**                  |
| Total trades            | numero de operaciones                                    | **> 30** (obligatorio)     | **> 60** (deseable)        |
| Avg holding period      | dias promedio por operacion                              | informativo                | informativo                |
| Exposure (%)            | % del tiempo con posicion abierta                        | informativo                | informativo                |

> (*) MDD < 10% es ambicioso para equity direccional con instrumentos tipo BYMA.
> Si el sistema es consistente (Sharpe > 1.0, PF > 1.8) pero MDD = 12-13%,
> puede pasar si se compensa con retorno. No descartar mecanicamente.
>
> (**) Win rate se evalua SIEMPRE junto con Avg Win / Avg Loss.
> Un sistema con WR 35% y payoff 3:1 es mejor que uno con WR 55% y payoff 0.8:1.
> La regla: WR * AvgWin - (1-WR) * AvgLoss > 0 (expectancy positiva).

### Parametros iniciales sugeridos

```yaml
# configs/backtest.yaml
capital_inicial: 100000
comision_pct: 0.10        # 0.1% por operacion (ida y vuelta = 0.2%)
slippage_pct: 0.05        # 0.05% deslizamiento estimado
stop_loss_mode: "atr"     # o "fixed_pct" o "level" (LL10/HH10)
take_profit_mode: "none"  # dejar correr, salir por senal contraria o trailing
position_size_mode: "fixed_pct"  # % fijo del capital por trade
position_size_pct: 5.0    # 5% del capital por trade
max_open_positions: 3     # maximo de posiciones simultaneas
```

### Gate Fase 1 (minimo para avanzar a Fase 2)
- **Sharpe > 0.5** en al menos 3 de 5 tickers
- **Profit factor > 1.3** en al menos 3 de 5 tickers
- **Max drawdown < 15%** en todos los tickers
- **Total trades > 30** por ticker (si no hay muestra, la metrica no vale)
- **Expectancy positiva**: WR * AvgWin - (1-WR) * AvgLoss > 0 en todos los tickers
- Si NO se cumple: revisar reglas de entrada/salida antes de avanzar

---

## Fase 2 — Walk-forward validation (3-4 dias)

### Objetivo
Verificar que los resultados no dependen de un periodo especifico.

### Tareas

| ID     | Tarea                                                       | Criterio de aceptacion                              |
|--------|-------------------------------------------------------------|-----------------------------------------------------|
| F2-01  | Implementar expanding window walk-forward                   | Minimo 4 ventanas de test de 6 meses cada una       |
| F2-02  | Re-calibrar modelo en cada ventana de train                 | Sin leakage entre ventanas                           |
| F2-03  | Calcular metricas de P&L por ventana                        | Tabla: ventana, sharpe, PF, MDD, return              |
| F2-04  | Calcular consistencia                                       | % de ventanas rentables                              |
| F2-05  | Guardar resultados en SQLite                                | Queryable por ventana y ticker                       |

### Esquema de ventanas sugerido

```
Ventana 1: train 2019-01 a 2022-06 → test 2022-07 a 2022-12
Ventana 2: train 2019-01 a 2023-06 → test 2023-07 a 2023-12
Ventana 3: train 2019-01 a 2024-06 → test 2024-07 a 2024-12
Ventana 4: train 2019-01 a 2025-06 → test 2025-07 a 2025-12
```

### Gate Fase 2 (minimo para avanzar a Fase 3)
- **>60% de ventanas con Sharpe > 0** (minimo 3 de 4 rentables)
- **Ninguna ventana con MDD > 20%**
- **Sharpe promedio across windows > 0.3**
- Si NO se cumple: el sistema no es estable, volver a Fase 1

### Target operativo Fase 2 (para considerar go-live)
- **>75% de ventanas con Sharpe > 0.5**
- **Ninguna ventana con MDD > 15%**
- **Sharpe promedio across windows > 0.7**

---

## Fase 3 — Risk management (2-3 dias)

### Objetivo
Asegurar que una mala racha no destruya la cuenta.

### Tareas

| ID     | Tarea                                                       | Criterio de aceptacion                              |
|--------|-------------------------------------------------------------|-----------------------------------------------------|
| F3-01  | Implementar position sizing por ATR o % fijo                | Nunca arriesgar > 2% del capital por trade           |
| F3-02  | Implementar portfolio heat limit                            | Riesgo total abierto < 6% del capital                |
| F3-03  | Implementar circuit breaker                                 | Pausar trading si drawdown > 10% en 1 mes            |
| F3-04  | Re-correr backtest con risk management activo               | Comparar metricas con y sin RM                       |
| F3-05  | Tests unitarios de risk rules                               | Edge cases: posiciones simultaneas, gaps              |

### Reglas de risk management

| Regla                    | Valor                | Justificacion                          |
|--------------------------|----------------------|----------------------------------------|
| Max riesgo por trade     | 2% del capital       | Estandar profesional                   |
| Max portfolio heat       | 6% del capital       | 3 trades abiertos x 2%                 |
| Circuit breaker mensual  | -10% drawdown        | Parar, revisar, no operar por inercia  |
| Circuit breaker total    | -15% drawdown        | Apagar sistema, revisar todo           |
| Max trades por dia       | 2                    | Evitar overtrading en volatilidad      |

### Gate Fase 3
- Backtest con RM activo tiene MDD < 15%
- Ningun trade individual pierde > 2.5% del capital
- Tests unitarios pasan

---

## Fase 4 — Paper trading (4-8 semanas)

### Objetivo
Verificar en tiempo real que las senales coinciden con lo que el backtest predecia.

### Tareas

| ID     | Tarea                                                       | Criterio de aceptacion                              |
|--------|-------------------------------------------------------------|-----------------------------------------------------|
| F4-01  | Agregar modo "paper" al dashboard                           | Log de senales diarias sin ejecutar                  |
| F4-02  | Registrar senal diaria en SQLite (tabla paper_trades)       | Fecha, ticker, senal, entry, stop, estado            |
| F4-03  | Calcular P&L teorico diario                                 | Equity curve paper                                   |
| F4-04  | Comparar prediccion vs realidad cada semana                 | Reporte semanal automatico                           |
| F4-05  | Dashboard de paper trading en Streamlit                     | Ver posiciones abiertas, historicas, P&L acumulado   |

### Metricas de paper trading

| Metrica                         | Umbral                        |
|---------------------------------|-------------------------------|
| Correlacion senales vs outcome  | > 70%                         |
| Sharpe del periodo paper        | > 0.3                         |
| Max drawdown paper              | < 12%                         |
| Diferencia vs backtest          | < 30% desviacion en metricas  |

### Gate Fase 4
- Minimo 4 semanas de paper trading completadas
- Metricas paper dentro de 30% de desviacion vs backtest
- Si la diferencia es > 50%: algo esta mal, volver a Fase 1-2

---

## Fase 5 — Decision go-live (1 dia)

### Checklist go/no-go

| # | Pregunta                                                    | Requerido |
|---|-------------------------------------------------------------|-----------|
| 1 | Backtest con Sharpe > 0.5 en mayoria de tickers?            | SI        |
| 2 | Walk-forward con >60% ventanas rentables?                   | SI        |
| 3 | Max drawdown historico < 15%?                                | SI        |
| 4 | Risk management codificado y testeado?                       | SI        |
| 5 | Paper trading >= 4 semanas con metricas aceptables?          | SI        |
| 6 | Capital asignado es dinero que puedes perder 100%?           | SI        |
| 7 | Tienes disciplina para respetar el circuit breaker?          | SI        |
| 8 | El sistema puede correr sin intervencion manual?             | DESEABLE  |

**Si alguno de los items "SI" es NO: no operar con dinero real.**

---

## Fase 6 — Mejoras opcionales (solo si fases 0-5 pasan)

Estas mejoras solo se implementan si el sistema base ya es rentable.

| ID     | Mejora                                                      | Prioridad | Prerequisito        |
|--------|-------------------------------------------------------------|-----------|---------------------|
| F6-01  | MLP para clasificacion breakout vs rango                    | Media     | Fases 0-4 aprobadas |
| F6-02  | predict_proba + umbrales de confianza                       | Media     | F6-01               |
| F6-03  | LLM backtest (evaluar si suma precision)                    | Baja      | F6-01 con metricas  |
| F6-04  | Dashboard dark theme y UX operacional                       | Baja      | Fase 4 estable      |
| F6-05  | Alertas automaticas (Telegram, email)                       | Baja      | Fase 4 estable      |

---

## Umbrales de referencia rapida

### Dos niveles: gate minimo vs target operativo

| Indicador                     | Descartar     | Gate minimo    | Target live    | Excelente      |
|-------------------------------|---------------|----------------|----------------|----------------|
| Sharpe ratio                  | < 0.0         | **> 0.5**      | **> 1.0**      | > 1.5          |
| Profit factor                 | < 1.0         | **> 1.3**      | **> 1.8**      | > 2.5          |
| Max drawdown                  | > 25%         | **< 15%**      | **< 10%**      | < 7%           |
| Win rate (con payoff > 2:1)   | < 25%         | **> 35%**      | **> 45%**      | > 55%          |
| Avg win / avg loss            | < 0.8         | **> 1.5**      | **> 2.0**      | > 2.5          |
| Walk-forward consistency      | < 40%         | **> 60%**      | **> 75%**      | > 85%          |
| Total trades (por ticker)     | < 15          | **> 30**       | **> 60**       | > 100          |

> Regla de oro: PF alto + pocos trades = humo estadistico.
> Nunca confiar en una metrica con < 30 trades.

### Senales de alarma (detener y revisar)

- Sharpe negativo en el backtest completo
- Profit factor < 1.0 (pierdes mas de lo que ganas)
- Drawdown > 20% en cualquier ventana
- Menos de 30 trades en el backtest (no hay significancia estadistica)
- PF > 2.0 con < 20 trades (probablemente suerte, no edge)
- Resultados de paper trading difieren > 50% del backtest
- El modelo da > 80% HOLD (no genera suficientes senales para evaluar)
- Expectancy negativa: WR * AvgWin - (1-WR) * AvgLoss < 0

---

## Nota sobre over-engineering

> No mejorar lo que no esta medido.
> No agregar modelos si el backtest base no es rentable.
> No disenar dashboards bonitos para un sistema que pierde dinero.
> Cada mejora debe demostrar delta positivo medible en metricas de P&L.
> PF alto con pocas operaciones no es un sistema, es un accidente estadistico.

---

## Archivos clave del proyecto

| Archivo                                      | Proposito                                    |
|----------------------------------------------|----------------------------------------------|
| `src/debate_trading/backtest/engine.py`      | Motor de backtest de P&L (por crear)         |
| `src/debate_trading/backtest/risk.py`        | Reglas de risk management (por crear)        |
| `src/debate_trading/evaluation/direction_20d.py` | Clasificacion y features (existente)     |
| `scripts/evaluate_direction_20d.py`          | Script de evaluacion de modelos (existente)  |
| `scripts/gui_streamlit.py`                   | Dashboard Streamlit (existente)              |
| `configs/backtest.yaml`                      | Parametros del backtest (por crear)          |
| `reports/`                                   | Reportes de cada fase                        |
| `db/debate_trading.sqlite`                   | Persistencia de resultados                   |

---

*Ultima actualizacion: 2026-02-23*
