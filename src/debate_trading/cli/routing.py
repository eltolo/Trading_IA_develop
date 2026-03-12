from typing import Dict, Any, Callable, Optional
from agentes.asistente_codigo import procesar_pedido_codigo
from agentes.asistente_fundamental import procesar_pedido_fundamental
from agentes.comite_inversion import ejecutar_comite_inversion
from agentes.agente_react import ejecutar_agente_react_result
import re
import requests
import json
import config
from debate_trading.utils.parsing import extract_ticker

class RouteResult:
    def __init__(self, route: str, ticker: Optional[str], result: Dict[str, Any]):
        self.route = route
        self.ticker = ticker
        self.result = result

def classify_intent_with_llm(entrada: str) -> Dict[str, str]:
    """
    Usa un modelo ligero (gemma3:4b) para clasificar la intención y extraer el ticker.
    Devuelve un JSON: {"intent": "tecnico|fundamental|comite|react", "ticker": "AAPL|null"}
    """
    prompt = f"""
    Eres un clasificador de intenciones experto para un sistema financiero.
    Tu tarea es extraer la intención del usuario y el TICKER (símbolo bursátil) si existe.

    Entrada del Usuario: "{entrada}"

    INSTRUCCIONES CRÍTICAS:
    1. 'ticker': Debe ser un símbolo bursátil real (ej: AAPL, TSLA, GGAL, YPF).
       - Palabras como "MACRO", "MERCADO", "RIESGO", "PAIS", "INFLACION", "DOLAR", "BOLSA" **NO SON TICKERS**.
       - Si la pregunta es sobre macroeconomía (inflación, riesgo país, tasas), el ticker es null.
       - Si no hay un nombre de empresa explícito, ticker es null.

    2. 'intent': Elige una de estas categorías:
       - 'tecnico': Pide precio, gráfico, tendencia, volumen.
       - 'fundamental': Pide balance, deuda, PER, ganancias, ratios.
       - 'comite': Pide opinión, recomendación, consejo ("qué opinas", "compro o vendo").
       - 'react': Preguntas complejas, análisis macroeconómico, "pensar", "analiza el mercado", "riesgo país".

    EJEMPLOS:
    - "Precio de GGAL" -> {{"intent": "tecnico", "ticker": "GGAL"}}
    - "Analizame el balance de Apple" -> {{"intent": "fundamental", "ticker": "AAPL"}}
    - "¿Qué opinas de Tesla?" -> {{"intent": "comite", "ticker": "TSLA"}}
    - "Analiza la macro de argentina" -> {{"intent": "react", "ticker": null}}
    - "Cómo afecta el riesgo país a los bancos" -> {{"intent": "react", "ticker": null}}
    
    Responde ÚNICAMENTE con el JSON válido.
    """
    
    payload = {
        "model": getattr(config, 'OLLAMA_MODEL_FAST', 'gemma3:4b'),
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.0},
        "format": "json" # Forzamos salida JSON
    }
    
    try:
        resp = requests.post(f"{config.OLLAMA_HOST}/api/generate", json=payload, timeout=10)
        if resp.status_code == 200:
            return json.loads(resp.json().get("response", "{}"))
    except Exception as e:
        print(f"Error en clasificador LLM: {e}")
        return {}
    return {}

def route_and_execute(
    entrada: str,
    ejecutar_agente_react_result: Callable,
    ejecutar_comite_inversion: Callable,
    procesar_pedido_fundamental: Callable,
    procesar_pedido_codigo: Callable,
) -> RouteResult:
    
    # Intentamos clasificación con IA Rápida primero
    clasificacion = classify_intent_with_llm(entrada)
    intent_ia = clasificacion.get("intent")
    ticker_ia = clasificacion.get("ticker")
    
    print(f"DEBUG: IA Clasificó: Intent={intent_ia}, Ticker={ticker_ia}")

    # Fallback a lógica clásica si la IA falla o no encuentra ticker
    if not intent_ia or (intent_ia != 'react' and not ticker_ia):
        # Lógica legacy (Regex + Keywords)
        ticker = extract_ticker(entrada)
        
        # 0. MODO REACT
        if entrada.lower().startswith("react:") or "pensar" in entrada.lower():
            intent_ia = "react"
        # 1. COMITÉ
        elif any(k in entrada.lower() for k in ["que opinas", "que hago", "recomendacion", "consejo", "invertir"]):
            intent_ia = "comite"
        # 2. FUNDAMENTAL
        elif any(k in entrada.lower() for k in ["fundamental", "balance", "ganancias", "earnings", "per"]):
            intent_ia = "fundamental"
        else:
            intent_ia = "tecnico"
            
        ticker_ia = ticker
        print(f"DEBUG: Fallback Legacy: Intent={intent_ia}, Ticker={ticker_ia}")

    # Ejecución basada en la decisión (IA o Legacy)
    if intent_ia == "react":
        pregunta_limpia = entrada.replace("react:", "").strip()
        res = ejecutar_agente_react_result(pregunta_limpia)
        return RouteResult("react", None, res)

    if intent_ia == "comite" and ticker_ia:
        res = ejecutar_comite_inversion(entrada, ticker_ia)
        return RouteResult("comite", ticker_ia, res)
    
    elif intent_ia == "fundamental" and ticker_ia:
        res = procesar_pedido_fundamental(entrada, ticker_ia)
        return RouteResult("fundamental", ticker_ia, res)
        
    else:
        # Default: Técnico
        mensaje_a_procesar = entrada
        if not entrada.startswith("#codigo"):
            mensaje_a_procesar = "#codigo " + entrada
        
        # Si la IA encontró un ticker, aseguramos que esté en el mensaje para que el regex interno de procesar_pedido_codigo lo vea
        # Aunque procesar_pedido_codigo tiene su propio extractor, ayudarle no está de más.
        
        res = procesar_pedido_codigo(mensaje_a_procesar)
        return RouteResult("tecnico", ticker_ia, res)
