# utils/ejecutor_codigo.py

import subprocess
import tempfile
import os
import uuid
import sys

def ejecutar_codigo_en_entorno(codigo: str, entorno_conda: str = "trading") -> dict:
    resultado = {
        "stdout": "",
        "stderr": "",
        "archivo": ""
    }

    try:
        # 1. Crear script temporal
        nombre_archivo = f"temp_script_{uuid.uuid4().hex[:8]}.py"
        ruta_script = os.path.join(tempfile.gettempdir(), nombre_archivo)

        with open(ruta_script, 'w', encoding='utf-8') as f:
            f.write(codigo)

        resultado["archivo"] = ruta_script

        # 2. Determinar cómo ejecutar Python
        # Estrategia A: Usar el mismo Python que está corriendo este script (más seguro en entornos virtuales ya activos)
        executable = sys.executable
        
        # Estrategia B: Si estamos en Windows y queremos forzar Conda, el comando 'call conda activate' a veces falla
        # si no está en el PATH del shell hijo.
        # Mejor intentamos correrlo directamente con el python actual si tiene las librerías,
        # O asumimos que el usuario ya activó el entorno antes de correr main.py.
        
        # Comando simplificado: Usar el python actual para ejecutar el script hijo.
        # Esto asume que main.py ya está corriendo dentro del entorno correcto (trading).
        comando = f'"{executable}" "{ruta_script}"'

        # Si realmente necesitamos activar conda desde cero en un subproceso (más frágil en Windows):
        # comando = f'call conda activate {entorno_conda} && python "{ruta_script}"'

        # Ejecución
        proceso = subprocess.run(comando, shell=True, capture_output=True, text=True)
        resultado["stdout"] = proceso.stdout
        resultado["stderr"] = proceso.stderr

    except Exception as e:
        resultado["stderr"] = f"❌ Error interno al intentar ejecutar código: {str(e)}"

    return resultado
