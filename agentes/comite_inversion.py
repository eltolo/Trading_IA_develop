import logging
from typing import Dict, Any, List
import yfinance as yf
from agentes.asistente_codigo import procesar_pedido_codigo
from agentes.asistente_fundamental import procesar_pedido_fundamental
from utils.cliente_ollama import generar_codigo_con_ollama
import requests
import config

from debate_trading.utils.result import ok_result

logger = logging.getLogger(__name__)

def ejecutar_comite_inversion(mensaje: str, ticker: str) -> Dict[str, Any]:
    """
    Orquestador "Comité de Inversiones".
    1. Llama al Agente Técnico (Gráficos/Tendencias).
    2. Llama al Agente Fundamental (Balances/Ratios).
    3. Llama al Agente de Noticias (Sentimiento).
    4. El "Juez" (LLM) lee todos los informes y emite un veredicto final.
    """
    logger.info(f"🔔 COMITÉ DE INVERSIÓN CONVOCADO para: {ticker}")
    print(f"\n🔔 Convocando al Comité de Inversiones para analizar {ticker}...")

    informe_final = {
        "tecnico": "",
        "fundamental": "",
        "noticias": "",
        "veredicto": ""
    }

    # 1. Opinión del Analista Técnico
    print("   📊 Consultando al Analista Técnico...")
    try:
        # Forzamos una consulta técnica específica
        consulta_tecnica = f"Analisis tecnico de tendencia y volatilidad de {ticker} para corto plazo"
        res_tecnico = procesar_pedido_codigo(consulta_tecnica)
        informe_final["tecnico"] = res_tecnico.get("stdout", "Sin datos técnicos.")
    except Exception as e:
        informe_final["tecnico"] = f"Error técnico: {e}"

    # 2. Opinión del Analista Fundamental
    print("   💼 Consultando al Analista Fundamental...")
    try:
        res_fundamental = procesar_pedido_fundamental(f"Analisis fundamental de {ticker}", ticker)
        informe_final["fundamental"] = res_fundamental.get("stdout", "Sin datos fundamentales.")
    except Exception as e:
        informe_final["fundamental"] = f"Error fundamental: {e}"

    # 3. Opinión del Analista de Sentimiento (Noticias)
    print("   📰 Consultando las Últimas Noticias...")
    try:
        informe_final["noticias"] = _analizar_noticias(ticker)
    except Exception as e:
        informe_final["noticias"] = f"Error al leer noticias: {e}"

    # 4. El Juez (LLM) emite el Veredicto
    print("   👨‍⚖️  El Juez está deliberando...")
    informe_final["veredicto"] = _generar_veredicto(ticker, informe_final)

    # Formatear salida bonita
    salida_texto = f"""
=============================================================
🏛️  ACTA DEL COMITÉ DE INVERSIONES: {ticker}
=============================================================

📊 OPINIÓN TÉCNICA (Corto Plazo):
{_resumir_texto(informe_final['tecnico'])}

💼 OPINIÓN FUNDAMENTAL (Largo Plazo):
{_resumir_texto(informe_final['fundamental'])}

📰 SENTIMIENTO DE MERCADO (Noticias):
{informe_final['noticias'][:500]}...

-------------------------------------------------------------
👨‍⚖️  VEREDICTO FINAL DEL COMITÉ
-------------------------------------------------------------
{informe_final['veredicto']}
=============================================================
"""
    return ok_result(
        stdout=salida_texto,
        data={
            "ticker": ticker,
            "committee": informe_final,
        },
    )

def _analizar_noticias(ticker: str) -> str:
    """Descarga titulares recientes y los formatea."""
    try:
        # Suppress yfinance warnings
        logging.getLogger('yfinance').setLevel(logging.CRITICAL)
        
        noticias = yf.Ticker(ticker).news
        if not noticias:
            return "No se encontraron noticias recientes."
        
        texto_noticias = ""
        for n in noticias[:5]: # Top 5 noticias
            titulo = n.get('title', 'Sin título')
            link = n.get('link', '')
            texto_noticias += f"- {titulo} ({link})\n"
            
        return texto_noticias
    except Exception as e:
        return f"Error obteniendo noticias: {e}"

def _generar_veredicto(ticker: str, informes: Dict[str, str]) -> str:
    """Usa el LLM para sintetizar las opiniones contradictorias."""
    prompt = f"""
    Actúa como el Director de Inversiones (CIO) de un fondo de cobertura.
    Tienes tres informes sobre la acción {ticker}:
    
    1. INFORME TÉCNICO (Gráficos/Tendencia):
    {informes['tecnico'][:1000]}
    
    2. INFORME FUNDAMENTAL (Balances/Valoración):
    {informes['fundamental'][:1000]}
    
    3. NOTICIAS RECIENTES (Sentimiento):
    {informes['noticias'][:1000]}
    
    TU TAREA:
    Escribe una CONCLUSIÓN EJECUTIVA (Veredicto) de 3 párrafos.
    - Párrafo 1: Resume la situación técnica y fundamental.
    - Párrafo 2: Analiza el impacto de las noticias recientes (Sentimiento).
    - Párrafo 3: RECOMENDACIÓN FINAL CLARA: [COMPRAR / VENDER / MANTENER / ESPERAR]. Justifica tu decisión ponderando los tres factores.
    
    Sé directo y profesional.
    """
    
    # Usamos la API de texto directamente (similar a asistente_fundamental)
    payload = {
        "model": "llama3:latest",
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3}
    }
    try:
        resp = requests.post(
            f"{config.OLLAMA_HOST}/api/generate",
            json=payload,
            timeout=config.OLLAMA_TIMEOUT,
        )
        if resp.status_code == 200:
            return resp.json().get("response", "El juez no pudo emitir veredicto.")
    except Exception:
        return "Error al contactar al Juez."
    return "Sin respuesta."

def _resumir_texto(texto: str) -> str:
    """Limpia un poco el texto para que no sea tan largo en el reporte final."""
    # Quitamos líneas vacías excesivas
    lineas = [l.strip() for l in texto.split('\n') if l.strip()]
    return "\n".join(lineas[:10]) + ("\n... (ver logs para detalle completo)" if len(lineas) > 10 else "")
