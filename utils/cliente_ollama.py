import requests
import logging
from typing import Optional
import config

logger = logging.getLogger(__name__)

def obtener_modelo_disponible() -> str:
    """
    Consulta la API de Ollama para ver qué modelos están disponibles.
    Elige el mejor modelo para código basándose en la lista de preferencia en config.py.
    """
    try:
        url = f"{config.OLLAMA_HOST}/api/tags"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            modelos_disponibles = [m['name'] for m in data.get('models', [])]
            
            # Buscamos en orden de preferencia
            if hasattr(config, 'MODELOS_PREFERIDOS'):
                for preferido in config.MODELOS_PREFERIDOS:
                    if preferido in modelos_disponibles:
                        logger.info(f"Modelo seleccionado (Preferencia): {preferido}")
                        return preferido
            
            # Si no hay ninguno de los preferidos, usamos el primero que aparezca
            if modelos_disponibles:
                logger.info(f"Modelo seleccionado (Fallback): {modelos_disponibles[0]}")
                return modelos_disponibles[0]

    except Exception as e:
        logger.warning(f"No se pudo detectar modelos en Ollama ({e}). Usando default.")
    
    return config.OLLAMA_MODEL_DEFAULT

def generar_codigo_con_ollama(prompt_usuario: str) -> Optional[str]:
    """
    Envía el prompt al LLM local y retorna solo el bloque de código Python.
    """
    modelo = obtener_modelo_disponible()
    
    system_prompt = """
    Eres un experto Desarrollador Python especializado en Finanzas y Trading Algorítmico.
    Tu tarea es generar código Python ejecutable para resolver la consulta del usuario.
    
    REGLAS ESTRICTAS:
    1. Responde ÚNICAMENTE con código Python dentro de bloques markdown ```python ... ```.
    2. NO incluyas explicaciones, saludos ni texto fuera del bloque de código.
    3. Usa las librerías: yfinance, pandas, numpy, matplotlib.pyplot.
    4. Guarda los gráficos generados en 'outputs/graficos/' con nombres descriptivos (ej: 'grafico_aapl.png').
    5. Guarda los datos procesados (CSVs) en 'outputs/datos/'.
    6. Usa print() para mostrar los resultados finales en consola (precio, volatilidad, resumen).
    7. Maneja errores con try/except para que el script no falle abruptamente.
    8. Asegúrate de que el código sea completo y ejecutable por sí mismo.
    9. IMPORTANTE: Cuando uses pandas, evita 'Timestamp.utcnow()', usa 'Timestamp.now(tz="UTC")' para evitar advertencias de deprecación.
    """

    full_prompt = f"Consulta del usuario: '{prompt_usuario}'\n\nGenera el código Python para esto:"

    payload = {
        "model": modelo,
        "prompt": full_prompt,
        "system": system_prompt,
        "stream": False,
        "options": {
            "temperature": 0.2, # Baja temperatura para código más preciso
            "num_predict": 4096 # Aumentado para modelos grandes como deepseek
        }
    }

    try:
        logger.info(f"Enviando consulta a Ollama ({config.OLLAMA_HOST}) usando modelo {modelo}...")
        response = requests.post(f"{config.OLLAMA_HOST}/api/generate", json=payload, timeout=config.OLLAMA_TIMEOUT)
        response.raise_for_status()
        
        resultado = response.json().get('response', '')
        return _limpiar_codigo(resultado)

    except requests.exceptions.Timeout:
        logger.error("El LLM tardó demasiado en responder (Timeout).")
        return None
    except requests.exceptions.ConnectionError:
        logger.error(f"No se pudo conectar a Ollama en {config.OLLAMA_HOST}. Verifica la IP y que esté corriendo.")
        return None
    except Exception as e:
        logger.error(f"Error al consultar Ollama: {e}")
        return None

def _limpiar_codigo(texto_llm: str) -> str:
    """
    Extrae el contenido dentro de ```python ... ``` o devuelve el texto si no hay markdown.
    """
    import re
    patron = r"```python\s*(.*?)\s*```"
    match = re.search(patron, texto_llm, re.DOTALL)
    if match:
        return match.group(1)
    
    # Si no hay etiquetas python, busca bloques genéricos
    patron_generico = r"```\s*(.*?)\s*```"
    match_gen = re.search(patron_generico, texto_llm, re.DOTALL)
    if match_gen:
        return match_gen.group(1)
        
    return texto_llm
