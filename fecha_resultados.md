# Resultados - 2026-03-11

## Configuracion

- Hipotesis activas: H_BYMA_002 y H_BYMA_003 (base loose).
- Universo BYMA (portfolio multi-ticker): GGAL.BA, YPFD.BA, PAMP.BA, TXAR.BA, ALUA.BA, TGSU2.BA, LOMA.BA, CEPU.BA, COME.BA, BYMA.BA, BBAR.BA, BMA.BA, SUPV.BA, EDN.BA, TRAN.BA.
- Splits: in-sample 2015-01-01..2019-12-31, out-sample 2020-01-01..2021-12-31, walk-forward train 5y / test 2y rolling 1y.
- Risk filter: solo regimen risk_on.
- Volatility position sizing: target_vol 0.25, min 2%, max 15%.
- Costos: slippage 10 bps, comisiones BYMA (buy 0.5% + fee 0.2%, sell 0.5% + fee 0.2%), rollover 0.

## Template base (tabla)

| hypothesis | split | equity_end_mean | sharpe_mean | max_dd_mean | exposure_avg | exposure_max | trades | profit_factor | expectancy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Resultados WF (portfolio combinado)

Fuente: reports/experiments/hypotheses_20260311_234129.csv

| hypothesis | split | equity_end_mean | sharpe_mean | max_dd_mean | exposure_avg | exposure_max | trades | profit_factor | expectancy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H_BYMA_002 | in_sample | 103083.63 | 0.8843 | -0.7313 | 0.00681 | 0.04678 | 139 | 2.8923 | 21.8763 |
| H_BYMA_002 | out_sample | 100985.19 | 1.4767 | -0.3017 | 0.00495 | 0.04055 | 53 | 3.0720 | 18.7706 |
| H_BYMA_003 | in_sample | 103083.63 | 0.8843 | -0.7313 | 0.00681 | 0.04678 | 139 | 2.8923 | 21.8763 |
| H_BYMA_003 | out_sample | 100985.19 | 1.4767 | -0.3017 | 0.00495 | 0.04055 | 53 | 3.0720 | 18.7706 |

Nota: H_BYMA_002 y H_BYMA_003 ahora son equivalentes (estrategia combinada byma_combo_loose).

## Regimen (risk_on / neutral / risk_off)

Fuente: reports/experiments/hypotheses_20260311_234129_regime.csv

- Risk_on concentra la mayor parte del edge (profit_factor alto).
- Neutral y Risk_off muestran profit_factor cercano a 0.

## Randomization test (out_sample, 3 seeds)

Fuente: reports/experiments/hypotheses_20260311_234129_random.csv

| hypothesis | equity_end_mean | sharpe_mean | max_dd_mean | profit_factor | expectancy | trades_mean |
| --- | --- | --- | --- | --- | --- | --- |
| H_BYMA_002 | 99589.53 | -0.9663 | -0.6146 | 0.6833 | -1.8424 | 220.33 |
| H_BYMA_003 | 99589.53 | -0.9663 | -0.6146 | 0.6833 | -1.8424 | 220.33 |

Interpretacion: la aleatorizacion degrada fuertemente los resultados, indicando que la senal no es aleatoria.

## Randomization (5 seeds)

- Archivos: reports/experiments/hypotheses_20260311_234129_random.csv y reports/experiments/hypotheses_20260311_234129_random_summary.csv.
