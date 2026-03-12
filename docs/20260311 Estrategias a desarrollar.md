Estrategias a investigar
# Nuevas hipótesis de investigación para BYMA

Objetivo: generar hipótesis adicionales con fundamento microestructural para mercados emergentes (BYMA) y evaluarlas mediante backtest con IS/OOS/WF.

Reglas generales:
- No optimizar parámetros en esta etapa.
- Usar datos diarios (OHLCV).
- Incluir costos de trading.
- Generar suficiente frecuencia de trades para validación estadística.
- Cada hipótesis debe ser falsable.

---

# H_BYMA_005 — Volatility Compression Breakout (versión relajada)

Hipótesis:
En mercados emergentes, periodos de compresión de volatilidad suelen preceder movimientos direccionales fuertes.

Señal:
- calcular volatilidad histórica de 10 días y 60 días
- ratio_vol = vol_10 / vol_60

Condición de compresión:
ratio_vol < umbral_compresion

Entrada:
- si precio rompe máximo de N días → abrir largo
- si precio rompe mínimo de N días → abrir corto

Salida:
- trailing stop basado en ATR
- salida por tiempo máximo

Objetivo experimental:
aumentar frecuencia de trades respecto a H_BYMA_002.

---

# H_BYMA_006 — Short-Term Mean Reversion

Hipótesis:
Movimientos extremos diarios en acciones de BYMA tienden a revertirse parcialmente en días posteriores.

Señal:
zscore_ret = zscore del retorno diario sobre ventana de 20 días

Entrada:
- si zscore_ret > +2 → abrir corto
- si zscore_ret < -2 → abrir largo

Salida:
- retorno parcial hacia media
- stop basado en volatilidad

Objetivo experimental:
testear si shocks diarios generan reversión estadística.

---

# H_BYMA_007 — Short-Term Momentum

Hipótesis:
Movimientos direccionales de varios días pueden continuar debido a flujo institucional o noticias.

Señal:
mom = retorno acumulado últimos N días

Entrada:
- si mom > umbral positivo → largo
- si mom < umbral negativo → corto

Filtros:
- volatilidad mínima para evitar mercados laterales

Salida:
- stop ATR
- salida temporal

Objetivo experimental:
detectar persistencia de tendencia de corto plazo.

---

# H_BYMA_008 — Cross-Asset Divergence

Hipótesis:
Acciones correlacionadas en BYMA tienden a converger después de divergencias temporales.

Señal:
spread = retorno acumulado activo_A − retorno acumulado activo_B

Entrada:
- si |spread| > umbral estadístico → abrir trade de convergencia

Salida:
- cuando spread retorna hacia su media

Objetivo experimental:
testear convergencia entre activos altamente correlacionados.

---

# H_BYMA_009 — Calendar Effect

Hipótesis:
Existen patrones estadísticos en retornos relacionados con el calendario (fin de mes, inicio de mes).

Señal:
clasificar retornos por:
- día del mes
- última semana del mes
- primera semana del mes

Entrada:
- abrir posición si el retorno esperado histórico supera umbral estadístico.

Salida:
- cierre al final de ventana temporal.

Objetivo experimental:
detectar estacionalidad estadística.

---

# H_BYMA_010 — Range Compression Breakout

Hipótesis:
Cuando el rango de precios se contrae significativamente, aumenta la probabilidad de expansión posterior.

Señal:
range_ratio = rango_5_días / rango_60_días

Condición de compresión:
range_ratio < umbral_compresion

Entrada:
- ruptura del rango de compresión

Salida:
- trailing stop
- salida temporal

Objetivo experimental:
detectar expansiones de volatilidad tras periodos de baja actividad.

---

# Reglas de evaluación

Para cada hipótesis calcular:

- número total de trades
- exposure promedio
- Sharpe ratio
- max drawdown
- profit factor
- consistencia IS/OOS/WF

Criterios preliminares de supervivencia:

- trades_OOS ≥ 30
- Sharpe_OOS ≥ 0.4
- MDD < 15%
- consistencia IS/OOS razonable

Hipótesis que no cumplan estos criterios deben descartarse o reformularse.
