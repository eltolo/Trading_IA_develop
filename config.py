# Configuración del proyecto

# Configuración de Ollama (LLM Local)
OLLAMA_HOST = "http://192.168.1.20:11434"
OLLAMA_TIMEOUT = 480  # 8 minutos

# Selección de Modelo Inteligente
# Prioridad:
# 1. deepseek-coder-v2:lite (Excelente para código, 16B parámetros)
# 2. codellama:latest (Especializado en código)
# 3. llama3:latest (Generalista potente)
# 4. phi3:latest (Rápido y ligero)

MODELOS_PREFERIDOS = [
    "deepseek-coder-v2:lite",
    "codellama:latest",
    "qwen3:8b",
    "llama3:latest"
]

# El script `cliente_ollama.py` usará esta lista para elegir el mejor disponible.
OLLAMA_MODEL_DEFAULT = "llama3:latest" 
OLLAMA_MODEL_FAST = "phi3:latest" # Para tareas rápidas (Router, extracción)
