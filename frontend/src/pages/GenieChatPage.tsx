import React, { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { MessageSquarePlus, Send, Sparkles, User as UserIcon, Bot } from "lucide-react";
import { api, API_URL } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { useCart } from "../contexts/CartContext";
import { CartPanel } from "../components/CartPanel";
import { ToolExecutionCard } from "../components/ToolExecutionCard";
import { DishCard } from "../components/DishCard";
import { AuthModal } from "../components/AuthModal";
import type { ChatMessage, Conversation, MenuItem, ToolCallLog } from "../types";

const QUICK_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian.",
  "Get me a light Jain lunch",
  "Track my latest order",
];

export const GenieChatPage: React.FC = () => {
  const { user, token } = useAuth();
  const { addToCart, refreshCart } = useCart();
  const [searchParams, setSearchParams] = useSearchParams();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [cartError, setCartError] = useState("");

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const initialPromptHandled = useRef(false);

  const loadConversations = async () => {
    if (!user) return;
    try {
      const res = await api.get<Conversation[]>("/api/v1/chat/conversations");
      setConversations(res.data);
    } catch {}
  };

  useEffect(() => {
    loadConversations();
  }, [user]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    const p = searchParams.get("prompt");
    if (p && !initialPromptHandled.current) {
      initialPromptHandled.current = true;
      setSearchParams({}, { replace: true });
      if (user) {
        sendMessage(p);
      } else {
        setInput(p);
        setAuthModalOpen(true);
      }
    }
  }, [user, searchParams]);

  const selectConversation = (conv: Conversation) => {
    setActiveConvId(conv.id);
    setMessages(conv.messages || []);
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
  };

  const handleAddDish = async (item: MenuItem) => {
    setCartError("");
    try {
      await addToCart(item.id, 1, false);
    } catch (err: any) {
      if (err?.response?.status === 409) {
        if (window.confirm(`${err.response.data.detail}\n\nReplace your current cart with ${item.name}?`)) {
          await addToCart(item.id, 1, true);
        }
      } else {
        setCartError(err?.response?.data?.detail || "Could not add item");
      }
    }
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || streaming) return;
    if (!user || !token) {
      setAuthModalOpen(true);
      return;
    }

    setInput("");
    setCartError("");
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
      tool_calls: [],
      recommendations: [],
    };
    const assistantId = `a-${Date.now()}`;
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      tool_calls: [],
      recommendations: [],
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setStreaming(true);

    try {
      const response = await fetch(`${API_URL}/api/v1/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ conversation_id: activeConvId, message: text }),
      });

      if (!response.ok || !response.body) {
        throw new Error("Failed to connect to Genie stream");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split("\n\n");
        buffer = blocks.pop() || "";

        for (const block of blocks) {
          const lines = block.split("\n");
          let eventType = "message";
          let dataStr = "";
          for (const line of lines) {
            if (line.startsWith("event: ")) eventType = line.slice(7).trim();
            if (line.startsWith("data: ")) dataStr = line.slice(6);
          }
          if (!dataStr) continue;
          const data = JSON.parse(dataStr);

          if (eventType === "meta" && data.conversation_id) {
            setActiveConvId(data.conversation_id);
          } else if (eventType === "tool_start") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, tool_calls: [...m.tool_calls, data as ToolCallLog] }
                  : m
              )
            );
          } else if (eventType === "tool_result") {
            setMessages((prev) =>
              prev.map((m) => {
                if (m.id !== assistantId) return m;
                const updated = [...m.tool_calls];
                const idx = updated.findIndex((t) => t.tool === data.tool && t.status === "Running");
                if (idx >= 0) updated[idx] = data as ToolCallLog;
                else updated.push(data as ToolCallLog);
                return { ...m, tool_calls: updated };
              })
            );
          } else if (eventType === "recommendations") {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, recommendations: data.items || [] } : m))
            );
          } else if (eventType === "cart_updated") {
            await refreshCart();
          } else if (eventType === "token") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + (data.text || "") } : m
              )
            );
          } else if (eventType === "done") {
            loadConversations();
          }
        }
      }
    } catch (err: any) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, content: m.content || `Error: ${err.message || "Stream failed"}` }
            : m
        )
      );
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="mx-auto grid h-[calc(100vh-65px)] max-w-[1440px] grid-cols-1 gap-4 p-4 lg:grid-cols-12">
      {/* LEFT: Chat History & Profile */}
      <aside className="hidden flex-col rounded-3xl border border-plum-100 bg-white p-4 shadow-sm lg:col-span-3 lg:flex">
        <button
          onClick={startNewChat}
          className="mb-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-plum-700 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-plum-800"
        >
          <MessageSquarePlus className="h-4 w-4" />
          New Conversation
        </button>

        <div className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">
          Previous Chats
        </div>
        <div className="scrollbar-thin flex-1 space-y-1.5 overflow-y-auto">
          {conversations.length === 0 ? (
            <p className="py-4 text-center text-xs text-slate-400">No conversations yet</p>
          ) : (
            conversations.map((c) => (
              <button
                key={c.id}
                onClick={() => selectConversation(c)}
                className={`w-full truncate rounded-xl px-3 py-2 text-left text-xs font-semibold transition ${
                  activeConvId === c.id
                    ? "bg-plum-100 text-plum-900"
                    : "text-slate-600 hover:bg-slate-50"
                }`}
              >
                {c.title}
              </button>
            ))
          )}
        </div>

        {user && (
          <div className="mt-4 rounded-2xl border border-slate-100 bg-[#FFFBF5] p-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-plum-100 text-plum-700">
                <UserIcon className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-slate-900">{user.full_name}</p>
                <p className="truncate text-[11px] text-slate-500">
                  Diet: {user.preferences?.diet_type || "veg"} · {user.preferences?.default_city || "Bengaluru"}
                </p>
              </div>
            </div>
          </div>
        )}
      </aside>

      {/* CENTER: Streaming Chat & MCP Tool Visibility */}
      <main className="flex flex-col overflow-hidden rounded-3xl border border-plum-100 bg-white shadow-sm lg:col-span-6">
        <div className="flex items-center justify-between border-b border-plum-100 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-saffron-500" />
            <div>
              <h2 className="text-sm font-extrabold text-plum-900">Genie AI Assistant</h2>
              <p className="text-[11px] text-slate-500">Connected to Twiggy MCP Server (Streamable HTTP)</p>
            </div>
          </div>
          {!user && (
            <button
              onClick={() => setAuthModalOpen(true)}
              className="rounded-xl bg-plum-700 px-3 py-1.5 text-xs font-bold text-white"
            >
              Sign in to Order
            </button>
          )}
        </div>

        {cartError && (
          <div className="mx-4 mt-2 rounded-xl bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
            {cartError}
          </div>
        )}

        <div className="scrollbar-thin flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-3xl bg-plum-50 text-plum-700">
                <Bot className="h-7 w-7" />
              </div>
              <h3 className="text-lg font-bold text-slate-900">What are you craving today?</h3>
              <p className="mt-1 max-w-md text-xs text-slate-500">
                I extract your budget, spice level, delivery ETA, and allergies, then execute live MCP tools.
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {QUICK_PROMPTS.map((qp) => (
                  <button
                    key={qp}
                    onClick={() => sendMessage(qp)}
                    className="rounded-2xl border border-plum-200 bg-plum-50/50 px-3.5 py-2 text-xs font-semibold text-plum-800 hover:bg-plum-100"
                  >
                    {qp}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex flex-col gap-2 ${m.role === "user" ? "items-end" : "items-start"}`}
            >
              {m.role === "assistant" && m.tool_calls.length > 0 && (
                <div className="w-full max-w-xl space-y-2">
                  {m.tool_calls.map((tc, i) => (
                    <ToolExecutionCard key={`${tc.tool}-${i}`} tool={tc} />
                  ))}
                </div>
              )}

              {m.content && (
                <div
                  className={`max-w-xl whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.role === "user"
                      ? "bg-plum-700 text-white"
                      : "border border-slate-100 bg-[#FFFBF5] text-slate-800"
                  }`}
                >
                  {m.content}
                </div>
              )}

              {m.role === "assistant" && m.recommendations.length > 0 && (
                <div className="grid w-full max-w-xl gap-3 sm:grid-cols-2">
                  {m.recommendations.map((item) => (
                    <DishCard key={item.id} item={item} onAdd={handleAddDish} />
                  ))}
                </div>
              )}
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="border-t border-plum-100 bg-white p-3.5"
        >
          <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-[#FFFBF5] p-1.5">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={streaming}
              placeholder="Ask Genie for food, add D0001, or say 'Confirm order'..."
              className="flex-1 bg-transparent px-3 py-2 text-sm focus:outline-none"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-r from-plum-700 to-saffron-500 text-white shadow-sm transition hover:opacity-95 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </form>
      </main>

      {/* RIGHT: Live Shopping Cart */}
      <aside className="hidden lg:col-span-3 lg:block">
        <CartPanel />
      </aside>

      <AuthModal open={authModalOpen} onClose={() => setAuthModalOpen(false)} />
    </div>
  );
};
