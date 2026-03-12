import logging
import yfinance as yf
import pandas as pd
from typing import Dict, Any, List
from utils.cliente_ollama import generar_codigo_con_ollama

from debate_trading.utils.result import err_result, ok_result

logger = logging.getLogger(__name__)

def procesar_pedido_fundamental(mensaje: str, ticker: str) -> Dict[str, Any]:
    """
    Agente Fundamental:
    1. Descarga datos financieros CLAVE de la empresa (Balance, Cashflow, Earnings).
    2. Construye un Prompt enriquecido para el LLM.
    3. Le pide al LLM que actúe como un Analista Senior y dé una conclusión probabilística.
    """
    logger.info(f"Iniciando Análisis Fundamental para {ticker}...")
    
    try:
        # 1. Recolección de Datos (Data Gathering)
        datos = _obtener_datos_fundamentales(ticker)
        
        if not datos:
            return err_result(
                stderr=f"No se encontraron datos fundamentales para {ticker}.",
                data={"ticker": ticker},
            )

        # 2. Construcción del Prompt de Experto
        prompt_analisis = _construir_prompt_analista(ticker, mensaje, datos)
        
        # 3. Consulta al Oráculo (LLM)
        logger.info(f"Solicitando opinión experta al LLM sobre {ticker}...")
        
        # Usamos una función especial que NO pide código Python, sino texto de análisis
        analisis = _consultar_llm_texto(prompt_analisis)

        return ok_result(
            stdout=f"\n--- 🧠 INFORME DE EXPERTO: {ticker} ---\n\n{analisis}",
            data={
                "ticker": ticker,
                "fundamentals": datos,
            },
        )

    except Exception as e:
        logger.error(f"Error en agente fundamental: {e}")
        return err_result(
            stderr=f"Error al analizar {ticker}: {e}",
            data={"ticker": ticker},
        )

def _obtener_datos_fundamentales(ticker: str) -> Dict[str, Any]:
    """Descarga métricas clave de yfinance."""
    try:
        # Suppress yfinance warnings
        logging.getLogger('yfinance').setLevel(logging.CRITICAL)
        
        obj = yf.Ticker(ticker)
        info = obj.info
        
        # Intentamos obtener datos recientes, manejando posibles fallos de la API
        try:
            balance = obj.balance_sheet.iloc[:, 0] if not obj.balance_sheet.empty else pd.Series()
            income = obj.income_stmt.iloc[:, 0] if not obj.income_stmt.empty else pd.Series()
            cashflow = obj.cashflow.iloc[:, 0] if not obj.cashflow.empty else pd.Series()
        except Exception:
            balance, income, cashflow = pd.Series(), pd.Series(), pd.Series()

        # Extraemos solo lo vital para no saturar el contexto del LLM
        datos_clave = {
            "Sector": info.get("sector", "N/A"),
            "Industria": info.get("industry", "N/A"),
            "PER (Price to Earnings)": info.get("trailingPE", "N/A"),
            "Forward PE": info.get("forwardPE", "N/A"),
            "PEG Ratio": info.get("pegRatio", "N/A"),
            "Beta": info.get("beta", "N/A"),
            "Market Cap": info.get("marketCap", "N/A"),
            "Ingresos (TTM)": info.get("totalRevenue", "N/A"),
            "Margen de Beneficio": info.get("profitMargins", "N/A"),
            "Deuda/Capital": info.get("debtToEquity", "N/A"),
            "Recomendación Analistas": info.get("recommendationKey", "N/A"),
            "Precio Objetivo Medio": info.get("targetMeanPrice", "N/A"),
            "Precio Actual": info.get("currentPrice", "N/A"),
            
            # Datos de Balance (Último reporte)
            "Efectivo Total": balance.get("Cash And Cash Equivalents", "N/A"),
            "Deuda Total": balance.get("Total Debt", "N/A"),
            
            # Datos de Estado de Resultados
            "Ganancia Bruta": income.get("Gross Profit", "N/A"),
            "EBITDA": income.get("EBITDA", "N/A"),
            
            # Flujo de Caja
            "Free Cash Flow": cashflow.get("Free Cash Flow", "N/A")
        }
        return datos_clave
    except Exception as e:
        logger.error(f"Error extrayendo datos de yfinance: {e}")
        return {}

def _construir_prompt_analista(ticker: str, mensaje_usuario: str, datos: Dict) -> str:
    """Crea el prompt para que el LLM razone."""
    
    # Formateamos los datos financieros en texto legible
    texto_datos = "\n".join([f"- {k}: {v}" for k, v in datos.items()])
    
    prompt = f"""
    Actúa como un Analista Financiero Senior de Wall Street (tipo Warren Buffett o Ray Dalio).
    
    Tu objetivo es analizar la empresa {ticker} y responder a la pregunta del usuario: "{mensaje_usuario}"
    
    Toma decisiones basadas en estos DATOS FUNDAMENTALES REALES extraídos ahora mismo:
    
    {texto_datos}
    
    TAREA:
    1. Analiza la salud financiera (Deuda, Márgenes, Flujo de Caja).
    2. Valora si está cara o barata (PER, PEG, Precio Objetivo).
    3. Evalúa el riesgo (Beta, Sector).
    4. CONCLUSIÓN PROBABILÍSTICA: Estima la probabilidad (Alta/Media/Baja) de que la acción suba en el mediano plazo, justificando con los datos.
    
    Sé conciso, profesional y directo. No uses descargos de responsabilidad genéricos ("No soy asesor..."), asume el rol de experto en simulación.
    """
    return prompt

def _consultar_llm_texto(prompt: str) -> str:
    """
    Versión simplificada de cliente_ollama para obtener TEXTO, no código.
    """
    import requests
    import config
    
    # Usamos llama3 (o el default) porque es mejor para razonar en texto que los modelos 'coder'
    modelo_razonamiento = "llama3:latest" 
    
    payload = {
        "model": modelo_razonamiento, 
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.4} 
    }
    
    try:
        resp = requests.post(
            f"{config.OLLAMA_HOST}/api/generate",
            json=payload,
            timeout=config.OLLAMA_TIMEOUT,
        )
        if resp.status_code == 200:
            return resp.json().get("response", "")
    except Exception as e:
        return f"Error consultando al analista virtual: {e}"
    return "Sin respuesta."
