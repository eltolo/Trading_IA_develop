import re
import logging
from typing import Dict, Any, Optional
from utils.cliente_ollama import generar_codigo_con_ollama
import config

from debate_trading.utils.parsing import extract_period, extract_ticker
from debate_trading.utils.result import err_result, ok_result
from debate_trading.utils.technical_engine import (
    compute_summary,
    render_summary_text,
    save_price_chart,
)

logger = logging.getLogger(__name__)

def procesar_pedido_codigo(mensaje: str) -> Dict[str, Any]:
    """
    Analiza el mensaje del usuario y decide si usar plantillas predefinidas (para velocidad/seguridad)
    o consultar al LLM (para flexibilidad).
    """
    logger.info(f"Procesando pedido: {mensaje}")
    
    # 1. Intentar usar plantillas rápidas si es algo estándar
    # (Esto ahorra tiempo si el LLM es lento, como indicó el usuario)
    ticker = extract_ticker(mensaje)
    periodo = extract_period(mensaje)
    intencion = _determinar_intencion_basica(mensaje)

    is_explicit_code = mensaje.strip().lower().startswith("#codigo")

    if ticker and not is_explicit_code:
        if intencion in {"precio", "volatilidad", "info"}:
            summary, meta = compute_summary(ticker, periodo)
            if summary is None:
                return err_result(
                    stderr=f"❌ No se pudo obtener datos de precio para {ticker}.",
                    data={"ticker": ticker, "period": periodo, **meta},
                )

            return ok_result(
                stdout=render_summary_text(summary),
                data={"ticker": ticker, "period": periodo, **meta},
            )

        if intencion == "grafico":
            try:
                from pathlib import Path

                out_path = save_price_chart(
                    ticker=ticker,
                    period=periodo,
                    out_dir=Path("outputs") / "graficos",
                )
                return ok_result(
                    stdout=f"Gráfico guardado en: {out_path}",
                    data={"ticker": ticker, "period": periodo, "chart": str(out_path)},
                )
            except Exception as e:
                return err_result(
                    stderr=f"❌ Error al generar gráfico para {ticker}: {e}",
                    data={"ticker": ticker, "period": periodo},
                )

    if not is_explicit_code:
        return err_result(
            stderr=(
                "❌ Solicitud no reproducible. Para análisis técnico preciso indica un ticker (ej: 'precio AAPL', 'grafico GGAL.BA 6mo'). "
                "Si querés ejecutar código generado por LLM, empezá el mensaje con '#codigo'."
            )
        )

    logger.info("Usando LLM Local para generar código (modo explícito #codigo)...")
    print("🤖 Consultando a tu IA local (esto puede demorar unos segundos o minutos)...")

    codigo = generar_codigo_con_ollama(mensaje)

    if not codigo:
        return err_result(
            stderr=f"❌ No se pudo generar código. Verifica que Ollama esté corriendo en {config.OLLAMA_HOST}.",
        )

    from utils.ejecutor_codigo import ejecutar_codigo_en_entorno

    logger.info("Ejecutando código generado (modo explícito #codigo)...")
    res = ejecutar_codigo_en_entorno(codigo)
    res.setdefault("data", {})
    return res

def _necesita_llm(mensaje: str) -> bool:
    """Determina si la consulta es compleja y requiere IA."""
    # Ampliamos las keywords para incluir preguntas naturales como "evolucionar", "futuro", "analisis"
    keywords_complejas = [
        "media movil", "rsi", "macd", "bollinger", "estrategia", 
        "comparar", "correlacion", "prediccion", "optimizar", 
        "backtest", "cruce", "tendencia", "soportes", "resistencias",
        "evolucionar", "futuro", "proyeccion", "analisis", "opiniones",
        "recomendacion", "comprar", "vender"
    ]
    mensaje_lower = mensaje.lower()
    
    # Si la intención básica es 'precio' (default) pero la frase es larga (> 5 palabras),
    # probablemente sea una pregunta natural compleja, así que mejor usar LLM.
    es_frase_larga = len(mensaje.split()) > 5
    
    return any(k in mensaje_lower for k in keywords_complejas) or es_frase_larga

def _determinar_intencion_basica(mensaje: str) -> str:
    m = mensaje.lower()
    if any(k in m for k in ['grafico', 'plot', 'chart']): return 'grafico'
    if any(k in m for k in ['volatilidad', 'riesgo']): return 'volatilidad'
    if any(k in m for k in ['info', 'fundamental']): return 'info'
    return 'precio'

def _generar_codigo_plantilla(intencion: str, ticker: str, periodo: str) -> str:
    # Plantillas optimizadas y rápidas
    # Usamos f-string con doble llave {{ }} para escapar llaves literales de f-string interno del código generado
    # OJO: La variable {ticker} viene de python externo, pero dentro del código generado también queremos usar f-strings.
    
    base_imports = f"""
import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
import logging
import datetime

# Definimos variables globales inyectadas
ticker = "{ticker}"
periodo = "{periodo}"

# Suppress yfinance warnings
logging.getLogger('yfinance').setLevel(logging.CRITICAL)

os.makedirs("outputs/datos", exist_ok=True)
os.makedirs("outputs/graficos", exist_ok=True)
print(f"--- Análisis Rápido para {{ticker}} ({{periodo}}) ---")
"""
    if intencion == 'precio':
        return base_imports + """
try:
    data = yf.Ticker(ticker).history(period="5d")
    if not data.empty:
        print(f"Precio: {data['Close'].iloc[-1]:.2f}")
        if len(data) > 1:
            cambio = data['Close'].iloc[-1] - data['Close'].iloc[-2]
            print(f"Var 24h: {cambio:.2f}")
    else:
        print("Sin datos.")
except Exception as e:
    print(f"Error al obtener datos: {e}")
"""
    elif intencion == 'grafico':
        return base_imports + """
try:
    data = yf.download(ticker, period=periodo, progress=False)
    if not data.empty:
        plt.figure(figsize=(10,6))
        # Manejo robusto de MultiIndex (yfinance nuevo)
        if isinstance(data.columns, pd.MultiIndex):
            try:
                y = data['Close'][ticker] 
            except KeyError:
                y = data['Close'].iloc[:, 0]
        else:
            y = data['Close']
        
        plt.plot(y, label=ticker)
        plt.title(f'Precio {ticker}')
        plt.legend()
        plt.grid(True)
        path = f"outputs/graficos/{ticker}_{periodo}.png"
        plt.savefig(path)
        print(f"Gráfico guardado en: {path}")
    else:
        print("Sin datos para graficar.")
except Exception as e:
    print(f"Error al generar gráfico: {e}")
"""
    # ... (Se pueden agregar más plantillas si se desea)
    return base_imports + """
# Fallback genérico a precio
try:
    data = yf.Ticker(ticker).history(period="5d")
    print(data.tail())
except Exception as e:
    print(f"Error: {e}")
"""
