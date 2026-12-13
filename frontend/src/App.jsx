import { useEffect, useRef, useState } from "react";
import Header from "./components/Header.jsx";
import MessageBubble from "./components/MessageBubble.jsx";
import SuggestedQuestions from "./components/SuggestedQuestions.jsx";
import ChatInput from "./components/ChatInput.jsx";
import TypingIndicator from "./components/TypingIndicator.jsx";

const WELCOME =
  "Hello! Welcome to Zyro Dynamics HR Help Desk.\nI'm your AI HR assistant. Ask me anything about company policies, leaves, benefits, attendance, reimbursements and more.";

const welcomeMessage = { id: "welcome", role: "assistant", text: WELCOME, sources: [], welcome: true };

// Calls the FastAPI backend. "/api" is forwarded to http://127.0.0.1:8000 by Vite (see vite.config.js).
async function askBackend(question) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 60000);
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: controller.signal,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || `Server error (${res.status}). Please try again.`);
    }
    return data;
  } catch (err) {
    if (err.name === "AbortError") throw new Error("The request took too long. Please try again.");
    if (err instanceof TypeError) {
      throw new Error("Cannot reach the HR server. Make sure the backend is running on port 8000.");
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export default function App() {
  const [messages, setMessages] = useState([welcomeMessage]);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function sendQuestion(text) {
    const question = text.trim();
    if (!question || loading) return;
    setMessages((m) => [...m, { id: crypto.randomUUID(), role: "user", text: question }]);
    setLoading(true);
    try {
      const data = await askBackend(question);
      setMessages((m) => [
        ...m,
        { id: crypto.randomUUID(), role: "assistant", text: data.answer, sources: data.sources, found: data.found },
      ]);
    } catch (err) {
      setMessages((m) => [...m, { id: crypto.randomUUID(), role: "assistant", text: err.message, error: true }]);
    } finally {
      setLoading(false);
    }
  }

  const onlyWelcome = messages.length === 1;

  return (
    <div className="app">
      <Header onClear={() => setMessages([welcomeMessage])} canClear={!onlyWelcome && !loading} />
      <main className="chat">
        <div className="chat-scroll">
          {messages.map((m) => (
            <MessageBubble key={m.id} message={m} />
          ))}
          {onlyWelcome && <SuggestedQuestions onPick={sendQuestion} disabled={loading} />}
          {loading && <TypingIndicator />}
          <div ref={bottomRef} />
        </div>
      </main>
      <ChatInput onSend={sendQuestion} disabled={loading} />
    </div>
  );
}
