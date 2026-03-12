import sys
import logging
import re
from agentes.asistente_codigo import procesar_pedido_codigo
from agentes.asistente_fundamental import procesar_pedido_fundamental
from agentes.comite_inversion import ejecutar_comite_inversion
from agentes.agente_react import ejecutar_agente_react

# Configuración de Logging según reglas del usuario
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def main():
    """
    Función principal del CLI de Debate Trading.
    Ejecuta un bucle interactivo para recibir comandos del usuario.
    """
    logger.info("Iniciando Debate IA - CLI de Trading")
    print("=== Debate IA - CLI de Trading ===")
    print("Instrucciones: Escribe tu consulta de trading.")
    print("Ejemplos:")
    print(" - 'precio GGAL.BA' (Técnico/Rápido)")
    print(" - 'analisis fundamental de AAPL' (Experto/Lento)")
    print(" - 'que opinas de TSLA?' (Comité de Inversiones - Completo)")
    print(" - 'react: analiza el riesgo pais y como afecta a GGAL' (Agente Autónomo ReAct)")
    print("Escribe 'salir' o presiona Ctrl+C para terminar.\n")

    while True:
        try:
            # Input de usuario
            entrada = input("Usuario > ").strip()

            # Manejo de salida
            if not entrada:
                continue
            
            if entrada.lower() in ["salir", "exit", "quit"]:
                logger.info("Usuario solicitó salir de la aplicación.")
                print("Cerrando sesión. ¡Hasta luego!")
                break

            # --- ROUTER INTELIGENTE DE CUATRO VÍAS ---
            
            # 0. MODO REACT (Experimental)
            if entrada.lower().startswith("react:") or "pensar" in entrada.lower():
                pregunta_limpia = entrada.replace("react:", "").strip()
                logger.info(f"🧠 Activando Agente ReAct para: {pregunta_limpia}")
                resultado_texto = ejecutar_agente_react(pregunta_limpia)
                resultado = {"stdout": resultado_texto, "stderr": ""}
            
            else:
                # Lógica anterior (Comité, Fundamental, Técnico)
                
                # Extraer ticker primero para saber de qué hablamos
                match = re.search(r'\b[A-Za-z]{2,6}(\.[A-Za-z]{2})?\b|\b[A-Za-z]{2,5}-[A-Za-z]{2,5}\b', entrada)
                
                ticker = None
                blacklist = ["QUE", "COMO", "CUAL", "DONDE", "POR", "PARA", "CON", "SIN", "LOS", "LAS", "DEL", "HAGO", "HOLA", "ESTO", "ESO"]
                
                if match:
                    # Buscamos todos los candidatos posibles en la frase
                    candidatos = re.finditer(r'\b[A-Za-z]{2,6}(\.[A-Za-z]{2})?\b|\b[A-Za-z]{2,5}-[A-Za-z]{2,5}\b', entrada)
                    for c in candidatos:
                        t = c.group(0).upper()
                        if t not in blacklist:
                            # Si es ticker corto (2 letras), verificamos que no sea preposición
                            if len(t) == 2 and t in ["EL", "LA", "AL", "DE", "SE", "ME", "TE", "LE", "LO", "UN", "MI", "SU", "TU", "ES", "EN", "IR", "VA", "HA", "HE"]:
                                continue
                            ticker = t
                            break

                # INTENCIÓN 1: COMITÉ DE INVERSIÓN (Preguntas abiertas, opiniones generales)
                es_comite = any(k in entrada.lower() for k in [
                    "que opinas", "que hago", "recomendacion", "consejo", "invertir", 
                    "comprar o vender", "analisis completo", "informe"
                ])

                # INTENCIÓN 2: FUNDAMENTAL (Preguntas específicas de balances)
                es_fundamental = any(k in entrada.lower() for k in [
                    "fundamental", "balance", "ganancias", "earnings", "per", "ratio", 
                    "deuda", "analisis de empresa", "valoracion"
                ])

                if es_comite and ticker:
                    logger.info(f"Convocando Comité de Inversión para {ticker}")
                    resultado = ejecutar_comite_inversion(entrada, ticker)
                
                elif es_fundamental and ticker:
                    logger.info(f"Solicitando Análisis Fundamental para {ticker}")
                    resultado = procesar_pedido_fundamental(entrada, ticker)
                    
                else:
                    # INTENCIÓN 3: TÉCNICO / CÓDIGO (Default)
                    mensaje_a_procesar = entrada
                    if not entrada.startswith("#codigo"):
                        mensaje_a_procesar = "#codigo " + entrada
                        logger.info(f"Auto-agregando '#codigo' a la solicitud técnica...")

                    logger.info(f"Procesando solicitud técnica: {mensaje_a_procesar[:50]}...")
                    resultado = procesar_pedido_codigo(mensaje_a_procesar)

            # --- MOSTRAR RESULTADOS ---
            print("\n--- RESULTADO STDOUT ---")
            if resultado.get('stdout'):
                print(resultado['stdout'])
            else:
                print("(Sin salida estándar)")

            # Mostrar errores si existen
            stderr = resultado.get('stderr', '')
            if stderr:
                print("\n--- RESULTADO STDERR ---")
                print(stderr)
                logger.warning("La ejecución generó salida en STDERR.")
            
            logger.info("Ejecución finalizada correctamente.")

        except KeyboardInterrupt:
            print("\n\nOperación cancelada por el usuario.")
            logger.info("Interrupción por teclado (Ctrl+C).")
            break
        except Exception as e:
            logger.critical(f"Error inesperado en el bucle principal: {e}", exc_info=True)
            print(f"\n❌ Error crítico del sistema: {e}")

if __name__ == "__main__":
    main()
