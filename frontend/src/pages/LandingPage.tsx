import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Sparkles, ArrowRight, Star, Clock, ShieldCheck, Utensils, Cpu, CheckCircle2 } from "lucide-react";
import { api } from "../services/api";
import type { Restaurant } from "../types";

const SUGGESTED_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian.",
  "Get me a light Jain lunch in Mumbai",
  "Find high-rated South Indian breakfast in Bengaluru",
  "Dairy-free vegetarian dinner under ₹350",
];

const CATEGORIES = [
  { name: "South Indian", emoji: "🥞", color: "bg-amber-50 text-amber-800 border-amber-200" },
  { name: "North Indian", emoji: "🍛", color: "bg-orange-50 text-orange-800 border-orange-200" },
  { name: "Biryani", emoji: "🍚", color: "bg-rose-50 text-rose-800 border-rose-200" },
  { name: "Chinese", emoji: "🥡", color: "bg-red-50 text-red-800 border-red-200" },
  { name: "Street Food", emoji: "🥙", color: "bg-yellow-50 text-yellow-800 border-yellow-200" },
  { name: "Healthy", emoji: "🥗", color: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  { name: "Desserts", emoji: "🍨", color: "bg-purple-50 text-purple-800 border-purple-200" },
  { name: "Seafood", emoji: "🍤", color: "bg-sky-50 text-sky-800 border-sky-200" },
];

export const LandingPage: React.FC = () => {
  const [prompt, setPrompt] = useState("");
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const navigate = useNavigate();

  useEffect(() => {
    api
      .get<Restaurant[]>("/api/v1/restaurants?is_open=true&limit=6")
      .then((res) => setRestaurants(res.data))
      .catch(() => {});
  }, []);

  const launchChat = (text: string) => {
    const q = text.trim();
    if (!q) {
      navigate("/chat");
      return;
    }
    navigate(`/chat?prompt=${encodeURIComponent(q)}`);
  };

  return (
    <div className="min-h-screen bg-[#FFFBF5]">
      {/* Hero */}
      <section className="relative overflow-hidden px-4 pb-16 pt-12 sm:px-6 lg:pt-20">
        <div className="mx-auto max-w-5xl text-center">
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-5 inline-flex items-center gap-2 rounded-full border border-plum-200 bg-plum-50 px-4 py-1.5 text-xs font-bold text-plum-800"
          >
            <Sparkles className="h-3.5 w-3.5 text-saffron-500" />
            Powered by Model Context Protocol (MCP)
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 }}
            className="text-4xl font-extrabold tracking-tight text-plum-900 sm:text-6xl"
          >
            Your Food. Your AI.{" "}
            <span className="bg-gradient-to-r from-plum-700 to-saffron-500 bg-clip-text text-transparent">
              Your Choice.
            </span>
          </motion.h1>

          <p className="mx-auto mt-5 max-w-2xl text-base text-slate-600 sm:text-lg">
            Tell Genie what you're craving, your budget, spice level, and allergies in plain English.
            Our AI searches live menus, enforces your dietary rules, and orders via verified MCP tools.
          </p>

          {/* Prominent Chat Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              launchChat(prompt);
            }}
            className="mx-auto mt-8 flex max-w-2xl items-center gap-2 rounded-3xl border border-plum-200 bg-white p-2 shadow-xl shadow-plum-900/5"
          >
            <input
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="e.g. Order something spicy under ₹300 in 30 mins, no peanuts, I'm veg..."
              className="flex-1 bg-transparent px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
            />
            <button
              type="submit"
              className="flex items-center gap-2 rounded-2xl bg-gradient-to-r from-plum-700 to-saffron-500 px-5 py-3 text-sm font-bold text-white shadow-md transition hover:opacity-95"
            >
              Ask Genie
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {/* Suggested Prompts */}
          <div className="mx-auto mt-5 flex max-w-3xl flex-wrap justify-center gap-2">
            {SUGGESTED_PROMPTS.map((sp) => (
              <button
                key={sp}
                onClick={() => launchChat(sp)}
                className="rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 shadow-sm transition hover:border-plum-300 hover:bg-plum-50 hover:text-plum-800"
              >
                "{sp}"
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Popular Categories */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        <h2 className="text-xl font-extrabold text-plum-900">Popular Food Categories</h2>
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
          {CATEGORIES.map((cat) => (
            <button
              key={cat.name}
              onClick={() => navigate(`/restaurants?cuisine=${encodeURIComponent(cat.name)}`)}
              className={`flex flex-col items-center gap-2 rounded-2xl border p-4 text-center transition hover:-translate-y-0.5 hover:shadow-md ${cat.color}`}
            >
              <span className="text-2xl">{cat.emoji}</span>
              <span className="text-xs font-bold">{cat.name}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Popular Restaurants */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-extrabold text-plum-900">Popular Restaurants</h2>
          <button
            onClick={() => navigate("/restaurants")}
            className="text-sm font-bold text-plum-700 hover:underline"
          >
            View all →
          </button>
        </div>
        <div className="mt-4 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {restaurants.map((r) => (
            <div
              key={r.id}
              onClick={() => navigate(`/restaurants?id=${r.id}`)}
              className="cursor-pointer overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-lg"
            >
              <img
                src={r.image_url || "https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600"}
                alt={r.name}
                className="h-44 w-full object-cover"
              />
              <div className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-bold text-slate-900">{r.name}</h3>
                  <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2 py-0.5 text-xs font-bold text-emerald-700">
                    <Star className="h-3 w-3 fill-emerald-600" />
                    {r.rating.toFixed(1)}
                  </span>
                </div>
                <p className="mt-1 text-xs font-medium text-slate-500">
                  {r.cuisine} · {r.city}
                </p>
                <div className="mt-3 flex items-center justify-between text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-saffron-500" />
                    {r.estimated_delivery_minutes || 25} mins
                  </span>
                  <span className="font-semibold text-plum-700">{"₹".repeat(r.price_band)}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <h2 className="text-center text-2xl font-extrabold text-plum-900">How Twiggy Genie Works</h2>
        <div className="mt-8 grid gap-6 md:grid-cols-3">
          {[
            {
              icon: Utensils,
              title: "1. Describe Your Craving",
              desc: "Share your budget, spice preference, delivery window, and strict allergies in natural language.",
            },
            {
              icon: Cpu,
              title: "2. Transparent MCP Execution",
              desc: "Watch Genie call real MCP tools—search_restaurants, search_menu, and add_to_cart—live in chat.",
            },
            {
              icon: ShieldCheck,
              title: "3. Safe Confirmation & Live Tracking",
              desc: "Review your itemized cart, confirm explicitly, and track simulated delivery stages in real time.",
            },
          ].map(({ icon: Icon, title, desc }) => (
            <div key={title} className="rounded-3xl border border-plum-100 bg-white p-6 shadow-sm">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-plum-50 text-plum-700">
                <Icon className="h-6 w-6" />
              </div>
              <h3 className="font-bold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm text-slate-600">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-plum-100 bg-white py-8 text-center text-xs text-slate-500">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 sm:flex-row">
          <span className="font-semibold text-plum-900">Twiggy Genie · AI-Powered Food Ordering via MCP</span>
          <span className="inline-flex items-center gap-1">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
            Streamable HTTP MCP Endpoint Ready
          </span>
        </div>
      </footer>
    </div>
  );
};
