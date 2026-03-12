# Documentación del Proyecto: Debate Trading IA

## 📌 Estado Actual (v2.0 - Web Platform)

El sistema ha evolucionado de un CLI (Línea de Comandos) a una **Plataforma Web Completa** con arquitectura Cliente-Servidor.

### 🏗️ Arquitectura
1.  **Backend (Python/Flask):**
    *   **Router Inteligente Híbrido:**
        *   Usa `gemma3:4b` (vía Ollama) para clasificación semántica ultrarrápida (< 1s).
        *   Fallback a Regex/Keywords si la IA falla.
        *   Detecta 4 intenciones: `tecnico`, `fundamental`, `comite`, `react`.
    *   **Agentes Especializados:**
        *   `Asistente Técnico`: Usa `yfinance` + `matplotlib`.
        *   `Asistente Fundamental`: Analiza balances.
        *   `Comité de Inversión`: Simula debate entre 3 personas.
        *   `Agente ReAct`: Piensa paso a paso y usa herramientas (Precio, Noticias, Macro).
    *   **Persistencia:** Base de datos `SQLite` (`data/runs.db`) para guardar historial de chats.

2.  **Frontend (React + Vite + Tailwind):**
    *   Interfaz moderna tipo ChatGPT.
    *   Soporte Markdown (tablas, negritas, listas).
    *   Indicadores visuales de modo (`Mode: React`, `Ticker: AAPL`).

### 🚀 Logros Recientes
- [x] Migración a Web (Adiós consola negra).
- [x] Integración de `gemma3:4b` para evitar falsos positivos en tickers (ej: "MACRO" ya no es "Banco Macro").
- [x] Sistema ReAct funcional para preguntas complejas ("Analiza la macroeconomía").

---

## 📅 Próximos Pasos (To-Do List)

### 1. 🧠 Mejorar la Memoria del Agente (Contexto)
- **Problema:** Cada mensaje es independiente. Si dices "Analiza GGAL" y luego "¿Y qué opinas?", el sistema olvida que hablabas de GGAL.
- **Solución:** Implementar **Historial de Conversación** en el Backend. Pasar los últimos 3 mensajes al Router/Agente.

### 2. 📊 Dashboards Visuales en el Frontend
- **Idea:** Cuando pidas "Precio GGAL", en lugar de devolver texto plano o una imagen estática, devolver un JSON con datos históricos y que el Frontend renderice un **Gráfico Interactivo** (usando `Recharts` o `TradingView Widget`).
- **Estado:** Actualmente genera imágenes `.png` estáticas o tablas de texto.

### 3. 🛠️ Más Herramientas para el Agente ReAct
- **Faltante:** El agente ReAct a veces alucina datos macro.
- **Acción:** Conectar APIs reales (ej: API del Banco Central, FRED St. Louis, o Scraper de noticias financieras reales) para que `get_macro_data` devuelva datos frescos y reales.

### 4. ⚡ Optimización de Prompts
- Refinar aún más el prompt de `gemma3:4b` para casos borde complejos.
- Evaluar si `deepseek-r1:8b` (que ya tienes descargado) puede usarse para el análisis profundo sin ser demasiado lento.

### 5. 🐳 Dockerización (Opcional)
- Crear un `docker-compose.yml` para levantar Backend + Frontend + Ollama con un solo comando.

---

## 📝 Notas Técnicas para Desarrolladores

- **Iniciar Backend:**
  ```bash
  $env:PYTHONPATH = "D:\proyectos_python\Debate_trading\src"; python server.py
  ```
  *(Corre en puerto 5000)*

- **Iniciar Frontend:**
  ```bash
  cd frontend
  npm run dev
  ```
  *(Corre en puerto 5173 o 5174)*

- **Modelos Ollama Requeridos:**
  - `gemma3:4b` (Router Rápido)
  - `llama3:latest` o `deepseek-r1:8b` (Cerebro Analítico)
