import React, { useEffect, useState } from "react";
import { BarChart3, Users, UtensilsCrossed, ShoppingBag, Tag } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import type { AdminAnalytics, Coupon, Order } from "../types";

export const AdminPage: React.FC = () => {
  const { user } = useAuth();
  const [analytics, setAnalytics] = useState<AdminAnalytics | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [coupons, setCoupons] = useState<Coupon[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user || (user.role !== "platform_admin" && user.role !== "restaurant_admin")) return;
    Promise.all([
      api.get<AdminAnalytics>("/api/v1/admin/analytics"),
      api.get<Order[]>("/api/v1/admin/orders"),
      api.get<Coupon[]>("/api/v1/admin/coupons"),
    ])
      .then(([a, o, c]) => {
        setAnalytics(a.data);
        setOrders(o.data);
        setCoupons(c.data);
      })
      .catch((err) => setError(err?.response?.data?.detail || "Failed to load admin data"));
  }, [user]);

  if (!user || (user.role !== "platform_admin" && user.role !== "restaurant_admin")) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <h2 className="text-2xl font-extrabold text-red-700">403 — Admin Access Required</h2>
        <p className="mt-2 text-sm text-slate-600">
          Only authorized platform or restaurant administrators can view this dashboard.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <h1 className="mb-6 text-2xl font-extrabold text-plum-900">Admin Dashboard</h1>
      {error && <div className="mb-4 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      {analytics && (
        <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: "Total Orders", val: analytics.total_orders, icon: ShoppingBag },
            { label: "Active Orders", val: analytics.active_orders, icon: BarChart3 },
            { label: "Revenue (₹)", val: `₹${analytics.total_revenue.toFixed(0)}`, icon: BarChart3 },
            { label: "Customers", val: analytics.total_customers, icon: Users },
            { label: "Restaurants", val: analytics.total_restaurants, icon: UtensilsCrossed },
          ].map(({ label, val, icon: Icon }) => (
            <div key={label} className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-bold text-slate-500">
                <span>{label}</span>
                <Icon className="h-4 w-4 text-plum-600" />
              </div>
              <p className="mt-2 text-2xl font-extrabold text-plum-900">{val}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm lg:col-span-8">
          <h2 className="mb-4 font-bold text-plum-900">Recent Platform Orders</h2>
          <div className="space-y-2.5">
            {orders.slice(0, 10).map((o) => (
              <div
                key={o.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-100 bg-[#FFFBF5] p-3 text-xs"
              >
                <div>
                  <span className="font-mono font-bold text-plum-800">{o.id}</span> ·{" "}
                  <span className="font-semibold">{o.restaurant_name}</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-bold">₹{o.total_amount.toFixed(2)}</span>
                  <span className="rounded-full bg-plum-100 px-2.5 py-0.5 font-bold text-plum-800">
                    {o.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm lg:col-span-4">
          <div className="mb-4 flex items-center gap-2 font-bold text-plum-900">
            <Tag className="h-4 w-4 text-saffron-500" /> Active Coupons
          </div>
          <div className="space-y-2.5">
            {coupons.map((c) => (
              <div key={c.id} className="rounded-2xl border border-slate-100 bg-[#FFFBF5] p-3 text-xs">
                <p className="font-mono font-extrabold text-plum-800">{c.code}</p>
                <p className="mt-0.5 text-slate-600">{c.description}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
