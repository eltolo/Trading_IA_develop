from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from pathlib import Path
import threading
import webbrowser
import logging
import uuid

# Importamos lógica de negocio
from debate_trading.cli.routing import route_and_execute
from debate_trading.persistence.sqlite_store import SqliteRunStore

# Importamos agentes para inyectar
from agentes.agente_react import ejecutar_agente_react_result
from agentes.comite_inversion import ejecutar_comite_inversion
from agentes.asistente_fundamental import procesar_pedido_fundamental
from agentes.asistente_codigo import procesar_pedido_codigo

# Configuración
OUTPUTS_DIR = Path("outputs")
DB_PATH = Path("data/runs.db")
store = SqliteRunStore(DB_PATH)

app = Flask(__name__, static_folder='static')
CORS(app)

# --- API ENDPOINTS ---

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    mensaje = data.get('message', '')
    
    if not mensaje:
        return jsonify({"error": "Empty message"}), 400

    try:
        # Enrutamos y ejecutamos
        result = route_and_execute(
            mensaje,
            ejecutar_agente_react_result,
            ejecutar_comite_inversion,
            procesar_pedido_fundamental,
            procesar_pedido_codigo
        )

        # Guardamos en DB
        run_id = uuid.uuid4().hex
        stdout_str = result.result.get('stdout', '')
        if isinstance(stdout_str, str):
            stdout_str = stdout_str
        else:
            stdout_str = str(stdout_str) # Fallback

        store.save_run(
            run_id=run_id,
            user_input=mensaje,
            route=result.route,
            ticker=result.ticker,
            stdout=stdout_str,
            stderr=result.result.get('stderr', ''),
            data={}
        )

        return jsonify({
            "run_id": run_id,
            "response": stdout_str,
            "route": result.route,
            "ticker": result.ticker
        })
    except Exception as e:
        logging.error(f"Error in chat endpoint: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500

@app.route('/api/history', methods=['GET'])
def get_history():
    runs = store.recent_runs(limit=20)
    return jsonify([{
        "run_id": r.run_id,
        "date": r.created_at_utc,
        "input": r.user_input,
        "route": r.route,
        "response": r.stdout[:200] + "..." # Preview
    } for r in runs])

@app.route('/outputs/<path:filename>')
def serve_output(filename):
    return send_from_directory(OUTPUTS_DIR, filename)

@app.route('/')
def index():
    return "<h1>Debate Trading API Running</h1><p>Use /api/chat to interact.</p>"

def run_server():
    print("🚀 Servidor Web iniciado en http://localhost:5000")
    app.run(port=5000, debug=False)

if __name__ == '__main__':
    run_server()
