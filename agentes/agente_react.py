import re
import logging
import requests
import config
from typing import List, Dict, Any, Callable

# Importamos las herramientas que ya creamos (reutilización)
from agentes.asistente_codigo import procesar_pedido_codigo
from agentes.asistente_fundamental import _obtener_datos_fundamentales
import yfinance as yf

logger = logging.getLogger(__name__)

# --- 1. DEFINICIÓN DE HERRAMIENTAS ---
# Estas son las "manos" del agente.

def tool_precio_tecnico(ticker: str) -> str:
    """Obtiene análisis técnico y precio actual."""
    res = procesar_pedido_codigo(f"precio y tendencia de {ticker}")
    return res.get("stdout", "Error obteniendo precio.")

def tool_datos_fundamentales(ticker: str) -> str:
    """Obtiene ratios financieros (PER, Deuda, etc)."""
    datos = _obtener_datos_fundamentales(ticker)
    return str(datos)

def tool_noticias(ticker: str) -> str:
    """Busca noticias recientes."""
    try:
        logging.getLogger('yfinance').setLevel(logging.CRITICAL)
        news = yf.Ticker(ticker).news[:3]
        return "\n".join([f"- {n['title']}" for n in news])
    except:
        return "No se encontraron noticias."

def tool_datos_macro(pais_o_indice: str) -> str:
    """Obtiene datos macroeconómicos (Simulado/Proxy)."""
    # Mapeo simple para demo
    if "arg" in pais_o_indice.lower():
        return "Riesgo País Argentina: ~1500 pts. Dólar CCL: ~1200 ARS. Inflación interanual: 200%."
    elif "usa" in pais_o_indice.lower() or "spy" in pais_o_indice.lower():
        spy = yf.Ticker("SPY").history(period="1d")['Close'].iloc[-1]
        tnx = yf.Ticker("^TNX").history(period="1d")['Close'].iloc[-1]
        return f"S&P 500 (SPY): {spy:.2f}. Tasa 10 años USA (TNX): {tnx:.2f}%."
    return "Datos macro no disponibles para esa región."

# Registro de herramientas
AVAILABLE_TOOLS = {
    "get_price_analysis": tool_precio_tecnico,
    "get_fundamentals": tool_datos_fundamentales,
    "get_news": tool_noticias,
    "get_macro_data": tool_datos_macro
}

# --- 2. CEREBRO REACT ---

SYSTEM_PROMPT_REACT = """
Eres un Agente Financiero Autónomo experto. Tu trabajo es responder preguntas de inversión utilizando herramientas.

Tienes acceso a las siguientes HERRAMIENTAS:
- get_price_analysis(ticker): Obtiene precio y tendencia técnica.
- get_fundamentals(ticker): Obtiene datos de balance y ratios.
- get_news(ticker): Obtiene noticias recientes.
- get_macro_data(region): Obtiene datos macro (usa 'argentina' o 'usa').

FORMATO DE PENSAMIENTO (Debes seguirlo ESTRICTAMENTE):

Question: la pregunta del usuario
Thought: debo pensar qué hacer paso a paso. ¿Qué información me falta?
Action: el nombre de la herramienta a usar (una por vez)
Action Input: el argumento para la herramienta (ej: AAPL)
Observation: el resultado de la herramienta (yo te lo daré)
... (repite Thought/Action/Observation las veces necesarias)
Thought: ya tengo suficiente información.
Final Answer: la respuesta final para el usuario.

IMPORTANTE:
- NO adivines datos. Usa las herramientas.
- Si te preguntan por una acción, revisa precio, fundamentales y noticias antes de dar un veredicto.
- Empieza SIEMPRE con "Thought:".
"""

def ejecutar_agente_react(pregunta: str, max_pasos: int = 5) -> str:
    """
    Ejecuta el bucle ReAct.
    """
    print(f"\n🧠 AGENTE REACT INICIADO: '{pregunta}'\n")
    
    historial = f"Question: {pregunta}\n"
    
    for i in range(max_pasos):
        # 1. LLM Piensa
        print(f"🔄 Paso {i+1}: Pensando...")
        respuesta_llm = _consultar_llm_react(historial)
        
        # Limpiamos respuesta para procesarla
        # A veces el LLM alucina y sigue escribiendo Observation por sí mismo. Cortamos eso.
        if "Observation:" in respuesta_llm:
            respuesta_llm = respuesta_llm.split("Observation:")[0]
        
        print(f"\033[94m{respuesta_llm.strip()}\033[0m") # Azul para el pensamiento
        historial += respuesta_llm + "\n"
        
        # 2. Detectar si terminó
        if "Final Answer:" in respuesta_llm:
            return respuesta_llm.split("Final Answer:")[1].strip()
        
        # 3. Detectar Acción
        match = re.search(r"Action: (\w+)\s*Action Input: (.*)", respuesta_llm, re.DOTALL)
        if match:
            tool_name = match.group(1).strip()
            tool_input = match.group(2).strip()
            
            # 4. Ejecutar Herramienta
            if tool_name in AVAILABLE_TOOLS:
                print(f"🛠️  Ejecutando: {tool_name}('{tool_input}')")
                try:
                    resultado = AVAILABLE_TOOLS[tool_name](tool_input)
                    # Recortar resultado si es muy largo para no saturar contexto
                    resultado_corto = resultado[:500] + "..." if len(resultado) > 500 else resultado
                except Exception as e:
                    resultado_corto = f"Error: {e}"
                
                observacion = f"Observation: {resultado_corto}\n"
                print(f"👀 Observación: {observacion.strip()}")
                historial += observacion
            else:
                historial += f"Observation: Error. La herramienta '{tool_name}' no existe. Usa una de: {list(AVAILABLE_TOOLS.keys())}\n"
        else:
            # Si el LLM no generó una acción válida pero tampoco Final Answer, forzamos
            historial += "Observation: No detecté ninguna acción. Por favor usa el formato 'Action: ... Action Input: ...' o da la 'Final Answer:'.\n"

    return "No pude llegar a una conclusión en los pasos permitidos."


def ejecutar_agente_react_result(pregunta: str, max_pasos: int = 5) -> str:
    # Función wrapper simple para mantener compatibilidad si es necesario, 
    # aunque main.py usa ejecutar_agente_react directamente.
    return ejecutar_agente_react(pregunta, max_pasos)


def _consultar_llm_react(historial_actual: str) -> str:
    """Envía el historial al LLM y obtiene el siguiente paso."""
    payload = {
        "model": config.OLLAMA_MODEL_DEFAULT,
        "prompt": "",
        "system": SYSTEM_PROMPT_REACT,
        "template": f"{SYSTEM_PROMPT_REACT}\n\n{historial_actual}", # Forzamos template crudo
        "stream": False,
        "options": {"stop": ["Observation:"]} # Detener al LLM antes de que alucine la observación
    }
    # Nota: La API de Ollama a veces ignora 'system' si se usa 'prompt' simple. 
    # Mejor concatenar todo en prompt o usar 'messages' si fuera chat.
    # Aquí usamos un truco de concatenación simple.
    
    full_prompt = f"{SYSTEM_PROMPT_REACT}\n\nHistorial actual:\n{historial_actual}\n\nContinúa con el siguiente Thought y Action:"
    
    payload["prompt"] = full_prompt
    
    try:
        resp = requests.post(f"{config.OLLAMA_HOST}/api/generate", json=payload, timeout=config.OLLAMA_TIMEOUT)
        if resp.status_code == 200:
            return resp.json().get("response", "")
    except Exception as e:
        return f"Error LLM: {e}"
    return ""
