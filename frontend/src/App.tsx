import { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Send, Bot, User, Loader2, BarChart2, Newspaper, Scale, BrainCircuit } from 'lucide-react';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  route?: string;
  ticker?: string;
  timestamp: Date;
}

const API_URL = 'http://localhost:5000/api/chat';

function App() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: "👋 ¡Hola! Soy tu **Analista de Inversiones IA**.\n\nPuedo ayudarte con:\n- 📈 **Análisis Técnico**: 'precio GGAL'\n- 💼 **Fundamental**: 'balance AAPL'\n- 🏛️ **Comité de Inversión**: 'que opinas de TSLA?'\n- 🧠 **Agente Autónomo**: 'react: analiza la macro de argentina'",
      timestamp: new Date(),
    }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const sendMessage = async () => {
    if (!input.trim()) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    try {
      const response = await axios.post(API_URL, { message: userMsg.content });
      
      const botMsg: Message = {
        id: response.data.run_id || Date.now().toString(),
        role: 'assistant',
        content: response.data.response || "No response content.",
        route: response.data.route,
        ticker: response.data.ticker,
        timestamp: new Date(),
      };

      setMessages(prev => [...prev, botMsg]);
    } catch (error) {
      console.error(error);
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        role: 'assistant',
        content: "❌ **Error**: No pude conectar con el servidor. Asegúrate de que `python server.py` esté corriendo.",
        timestamp: new Date(),
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const getRouteIcon = (route?: string) => {
    switch (route) {
      case 'tecnico': return <BarChart2 className="w-4 h-4 mr-1 text-blue-400" />;
      case 'fundamental': return <Newspaper className="w-4 h-4 mr-1 text-green-400" />;
      case 'comite': return <Scale className="w-4 h-4 mr-1 text-purple-400" />;
      case 'react': return <BrainCircuit className="w-4 h-4 mr-1 text-pink-400" />;
      default: return null;
    }
  };

  return (
    <div className="flex flex-col h-screen bg-gray-900 text-gray-100 font-sans">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 bg-gray-800 border-b border-gray-700 shadow-md">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-600 rounded-lg">
            <Bot className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent">
            Debate Trading IA
          </h1>
        </div>
        <div className="text-sm text-gray-400">
          v2.0 • Powered by Ollama
        </div>
      </header>

      {/* Chat Area */}
      <main className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6 scrollbar-thin scrollbar-thumb-gray-700 scrollbar-track-transparent">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex gap-4 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {msg.role === 'assistant' && (
              <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center flex-shrink-0 mt-1">
                <Bot className="w-5 h-5 text-blue-400" />
              </div>
            )}

            <div
              className={`max-w-[85%] md:max-w-[70%] rounded-2xl px-5 py-4 shadow-lg ${
                msg.role === 'user'
                  ? 'bg-blue-600 text-white rounded-br-none'
                  : 'bg-gray-800 border border-gray-700 text-gray-200 rounded-bl-none'
              }`}
            >
              {msg.role === 'assistant' && msg.route && (
                <div className="flex items-center mb-2 text-xs font-mono uppercase tracking-wider text-gray-400 border-b border-gray-700 pb-2">
                  {getRouteIcon(msg.route)}
                  <span>{msg.route} Mode</span>
                  {msg.ticker && <span className="ml-2 px-1.5 py-0.5 bg-gray-700 rounded text-gray-300">{msg.ticker}</span>}
                </div>
              )}
              
              <div className="prose prose-invert prose-sm max-w-none break-words">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {msg.content}
                </ReactMarkdown>
              </div>
              
              <div className="mt-2 text-[10px] text-gray-400 text-right opacity-70">
                {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </div>
            </div>

            {msg.role === 'user' && (
              <div className="w-8 h-8 rounded-full bg-blue-500 flex items-center justify-center flex-shrink-0 mt-1">
                <User className="w-5 h-5 text-white" />
              </div>
            )}
          </div>
        ))}
        
        {isLoading && (
          <div className="flex gap-4 justify-start animate-pulse">
            <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center flex-shrink-0">
              <Bot className="w-5 h-5 text-gray-500" />
            </div>
            <div className="bg-gray-800 rounded-2xl px-5 py-4 border border-gray-700 flex items-center gap-3">
              <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
              <span className="text-sm text-gray-400">Analizando mercado...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </main>

      {/* Input Area */}
      <footer className="p-4 bg-gray-800 border-t border-gray-700">
        <div className="max-w-4xl mx-auto relative">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyPress}
            placeholder="Pregunta sobre acciones, análisis o macroeconomía..."
            className="w-full bg-gray-900 text-gray-100 rounded-xl pl-4 pr-12 py-3 resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 border border-gray-700 shadow-inner min-h-[56px] max-h-32"
            rows={1}
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim() || isLoading}
            className="absolute right-2 bottom-2 p-2 bg-blue-600 hover:bg-blue-500 disabled:bg-gray-700 disabled:cursor-not-allowed rounded-lg transition-colors shadow-lg"
          >
            <Send className="w-5 h-5 text-white" />
          </button>
        </div>
        <div className="text-center mt-2 text-xs text-gray-500">
          Presiona Enter para enviar • Shift + Enter para nueva línea
        </div>
      </footer>
    </div>
  );
}

export default App;
