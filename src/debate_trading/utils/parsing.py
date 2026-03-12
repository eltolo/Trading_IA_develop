from typing import Optional
import re

def extract_ticker(mensaje: str) -> Optional[str]:
    # Regex mejorada: Acepta puntos (GGAL.BA), guiones (BTC-USD) y tickers de 2-6 letras.
    # Ahora es Case Insensitive para la búsqueda, pero devuelve en Mayúsculas.
    patron = r'\b[A-Za-z]{2,6}(\.[A-Za-z]{2})?\b|\b[A-Za-z]{2,5}-[A-Za-z]{2,5}\b'
    
    # Lista negra de palabras comunes que parecen tickers
    blacklist = [
        "COMO", "PUEDE", "LAS", "QUE", "PARA", "CON", "POR", "SIN", "SUS", "LOS", "DEL",
        "CODIGO", "PRECIO", "GRAFICO", "INFO", "DATO", "HOLA", "ESTO", "ESO", "ESTE", "ESE",
        "HAGO", "CON", "QUÉ", "QUE", "REACT", "ANALIZA", "RIESGO", "PAIS", "DIME", "AFECTA"
    ]
    
    # IMPORTANTE: Si el mensaje empieza con "#codigo", lo quitamos para que no confunda al regex
    mensaje_limpio = mensaje.replace("#codigo", "").strip()
    
    iterador = re.finditer(patron, mensaje_limpio)
    for m in iterador:
        candidato = m.group(0).upper()
        # Verificar que no esté en la lista negra y que no sea una palabra común de 2 letras
        if candidato not in blacklist:
            # Filtro adicional: Si es de 2 letras, ser más estricto (solo si no es palabra común español)
            if len(candidato) == 2 and candidato in ["EL", "LA", "AL", "DE", "SE", "ME", "TE", "LE", "LO", "UN", "MI", "SU", "TU", "ES", "EN", "IR", "VA", "HA", "HE"]:
                continue
            return candidato
            
    return None

def extract_period(mensaje: str) -> str:
    patron = r'\b(1d|5d|1mo|3mo|6mo|1y|2y|5y|10y|ytd|max)\b'
    match = re.search(patron, mensaje.lower())
    return match.group(0) if match else "1y"
