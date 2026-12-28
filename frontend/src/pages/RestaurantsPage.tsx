import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, Star, Clock, Filter, X } from "lucide-react";
import { api } from "../services/api";
import { useCart } from "../contexts/CartContext";
import { useAuth } from "../contexts/AuthContext";
import { DishCard } from "../components/DishCard";
import { AuthModal } from "../components/AuthModal";
import type { MenuItem, Restaurant } from "../types";

interface RestaurantDetail extends Restaurant {
  menu_items: MenuItem[];
}

export const RestaurantsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  const { addToCart } = useCart();

  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [selected, setSelected] = useState<RestaurantDetail | null>(null);
  const [q, setQ] = useState("");
  const [city, setCity] = useState("");
  const [cuisine, setCuisine] = useState(searchParams.get("cuisine") || "");
  const [maxPriceBand, setMaxPriceBand] = useState<string>("");
  const [minRating, setMinRating] = useState<string>("");
  const [vegOnly, setVegOnly] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [toast, setToast] = useState("");

  const fetchRestaurants = async () => {
    const params: Record<string, any> = { limit: 60 };
    if (q) params.q = q;
    if (city) params.city = city;
    if (cuisine) params.cuisine = cuisine;
    if (maxPriceBand) params.max_price_band = Number(maxPriceBand);
    if (minRating) params.min_rating = Number(minRating);
    const res = await api.get<Restaurant[]>("/api/v1/restaurants", { params });
    setRestaurants(res.data);
  };

  useEffect(() => {
    fetchRestaurants();
  }, [city, cuisine, maxPriceBand, minRating]);

  useEffect(() => {
    const rid = searchParams.get("id");
    if (rid) openRestaurant(rid);
  }, [searchParams]);

  const openRestaurant = async (id: string) => {
    const res = await api.get<RestaurantDetail>(`/api/v1/restaurants/${id}`);
    setSelected(res.data);
  };

  const handleAdd = async (item: MenuItem) => {
    if (!user) {
      setAuthOpen(true);
      return;
    }
    try {
      await addToCart(item.id, 1, false);
      setToast(`Added ${item.name} to cart`);
      setTimeout(() => setToast(""), 2500);
    } catch (err: any) {
      if (err?.response?.status === 409) {
        if (window.confirm(`${err.response.data.detail}\n\nReplace current cart?`)) {
          await addToCart(item.id, 1, true);
          setToast(`Added ${item.name} to cart`);
          setTimeout(() => setToast(""), 2500);
        }
      } else {
        setToast(err?.response?.data?.detail || "Could not add item");
      }
    }
  };

  const displayedMenu = (selected?.menu_items || []).filter((m) =>
    vegOnly ? m.veg_type === "veg" : true
  );

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded-2xl bg-plum-800 px-4 py-3 text-sm font-semibold text-white shadow-xl">
          {toast}
        </div>
      )}

      <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-plum-900">Discover Restaurants</h1>
          <p className="text-sm text-slate-500">120 curated kitchens across 6 Indian cities</p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            fetchRestaurants();
          }}
          className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-3.5 py-2 shadow-sm"
        >
          <Search className="h-4 w-4 text-slate-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search restaurant or cuisine..."
            className="w-56 text-sm focus:outline-none"
          />
          <button className="rounded-xl bg-plum-700 px-3 py-1.5 text-xs font-bold text-white">
            Search
          </button>
        </form>
      </div>

      {/* Filters */}
      <div className="mb-6 flex flex-wrap items-center gap-3 rounded-2xl border border-plum-100 bg-white p-3.5 shadow-sm">
        <div className="flex items-center gap-1.5 text-xs font-bold text-slate-500">
          <Filter className="h-3.5 w-3.5" /> Filters:
        </div>
        <select
          value={city}
          onChange={(e) => setCity(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold"
        >
          <option value="">All Cities</option>
          {["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>

        <select
          value={cuisine}
          onChange={(e) => setCuisine(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold"
        >
          <option value="">All Cuisines</option>
          {["South Indian", "North Indian", "Biryani", "Chinese", "Street Food", "Healthy", "Desserts", "Seafood"].map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>

        <select
          value={maxPriceBand}
          onChange={(e) => setMaxPriceBand(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold"
        >
          <option value="">Any Price</option>
          <option value="1">Budget (₹)</option>
          <option value="2">Moderate (₹₹)</option>
          <option value="3">Premium (₹₹₹)</option>
        </select>

        <select
          value={minRating}
          onChange={(e) => setMinRating(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold"
        >
          <option value="">Any Rating</option>
          <option value="4.0">4.0+ Stars</option>
          <option value="4.5">4.5+ Stars</option>
        </select>

        <label className="flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-emerald-700">
          <input
            type="checkbox"
            checked={vegOnly}
            onChange={(e) => setVegOnly(e.target.checked)}
            className="rounded text-emerald-600"
          />
          Veg Only Menu
        </label>
      </div>

      {/* Restaurant Grid */}
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {restaurants.map((r) => (
          <div
            key={r.id}
            onClick={() => openRestaurant(r.id)}
            className="cursor-pointer overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
          >
            <div className="relative">
              <img
                src={r.image_url || "https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600"}
                alt={r.name}
                className="h-40 w-full object-cover"
              />
              {!r.is_open && (
                <span className="absolute right-3 top-3 rounded-full bg-slate-900/80 px-2.5 py-1 text-xs font-bold text-white">
                  Closed
                </span>
              )}
            </div>
            <div className="p-4">
              <div className="flex items-start justify-between">
                <h3 className="font-bold text-slate-900">{r.name}</h3>
                <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2 py-0.5 text-xs font-bold text-emerald-700">
                  <Star className="h-3 w-3 fill-emerald-600" />
                  {r.rating.toFixed(1)}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {r.cuisine} · {r.city} · {r.open_hours}
              </p>
              <div className="mt-3 flex items-center justify-between text-xs text-slate-600">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5 text-saffron-500" />
                  {r.estimated_delivery_minutes || 25} mins
                </span>
                <span className="font-semibold text-plum-700">View Menu →</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Menu Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="flex max-h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-3xl bg-[#FFFBF5] shadow-2xl">
            <div className="flex items-center justify-between border-b border-plum-100 bg-white px-6 py-4">
              <div>
                <h2 className="text-xl font-extrabold text-plum-900">{selected.name}</h2>
                <p className="text-xs text-slate-500">
                  {selected.cuisine} · {selected.city} · {selected.is_open ? "Open Now" : "Currently Closed"}
                </p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-full p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="scrollbar-thin grid gap-3 overflow-y-auto p-6 sm:grid-cols-2">
              {displayedMenu.map((item) => (
                <DishCard key={item.id} item={item} onAdd={handleAdd} />
              ))}
            </div>
          </div>
        </div>
      )}

      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
    </div>
  );
};
