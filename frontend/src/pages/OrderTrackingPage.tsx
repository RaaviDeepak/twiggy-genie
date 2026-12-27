import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, Clock, PackageCheck, Truck, XCircle, Radio } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import type { Order } from "../types";

const STAGES = [
  "Pending",
  "Confirmed",
  "Preparing",
  "Ready for Pickup",
  "Picked Up",
  "Out for Delivery",
  "Delivered",
];

export const OrderTrackingPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [orders, setOrders] = useState<Order[]>([]);
  const [order, setOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);

  const loadOrder = async (orderId: string) => {
    try {
      const res = await api.get<Order>(`/api/orders/${orderId}`);
      setOrder(res.data);
    } catch {
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!user) {
      setLoading(false);
      return;
    }
    if (id) {
      loadOrder(id);
      const timer = setInterval(() => loadOrder(id), 4000);
      return () => clearInterval(timer);
    } else {
      api
        .get<Order[]>("/api/orders")
        .then((res) => setOrders(res.data))
        .finally(() => setLoading(false));
    }
  }, [id, user]);

  const handleCancel = async (orderId: string) => {
    try {
      const res = await api.post<Order>(`/api/orders/${orderId}/cancel`);
      setOrder(res.data);
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Cannot cancel order");
    }
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="text-base font-bold text-slate-700">Please sign in to view and track your orders.</p>
      </div>
    );
  }

  if (loading) {
    return <div className="p-10 text-center text-sm text-slate-500">Loading order details...</div>;
  }

  if (!id) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <h1 className="mb-6 text-2xl font-extrabold text-plum-900">Your Orders</h1>
        {orders.length === 0 ? (
          <div className="rounded-3xl border border-plum-100 bg-white p-10 text-center shadow-sm">
            <p className="text-sm text-slate-500">No orders placed yet.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {orders.map((o) => (
              <div
                key={o.id}
                onClick={() => navigate(`/orders/${o.id}`)}
                className="flex cursor-pointer items-center justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow-md"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold text-plum-800">{o.id}</span>
                    <span className="rounded-full bg-plum-50 px-2.5 py-0.5 text-xs font-bold text-plum-700">
                      {o.status}
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-slate-800">{o.restaurant_name}</p>
                  <p className="text-xs text-slate-500">
                    {o.items.length} item(s) · ₹{o.total_amount.toFixed(2)}
                  </p>
                </div>
                <span className="text-xs font-bold text-saffron-600">Track Live →</span>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (!order) {
    return <div className="p-10 text-center text-sm text-red-600">Order not found.</div>;
  }

  const currentIdx = STAGES.indexOf(order.status);
  const canCancel = ["Pending", "Confirmed", "Preparing"].includes(order.status);

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-extrabold text-plum-900">Order {order.id}</h1>
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-800">
              <Radio className="h-3 w-3 animate-pulse" />
              Simulated Delivery
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            {order.restaurant_name} · {order.delivery_address}
          </p>
        </div>

        {canCancel && (
          <button
            onClick={() => handleCancel(order.id)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-xs font-bold text-red-700 hover:bg-red-100"
          >
            <XCircle className="h-4 w-4" />
            Cancel Order
          </button>
        )}
      </div>

      {/* Status Banner */}
      <div className="mb-6 rounded-3xl bg-gradient-to-r from-plum-800 to-plum-700 p-6 text-white shadow-lg">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Truck className="h-8 w-8 text-saffron-400" />
            <div>
              <p className="text-xs uppercase tracking-wider text-plum-200">Current Status</p>
              <p className="text-2xl font-extrabold">{order.status}</p>
            </div>
          </div>
          <div className="flex items-center gap-2 rounded-2xl bg-white/10 px-4 py-2">
            <Clock className="h-4 w-4 text-saffron-300" />
            <span className="text-sm font-bold">
              {order.status === "Delivered"
                ? "Delivered"
                : order.status === "Cancelled"
                ? "Cancelled"
                : `ETA: ${order.estimated_delivery_minutes} mins`}
            </span>
          </div>
        </div>
      </div>

      {/* Timeline */}
      {order.status !== "Cancelled" && (
        <div className="mb-6 rounded-3xl border border-plum-100 bg-white p-6 shadow-sm">
          <h3 className="mb-4 font-bold text-slate-900">Live Order Progress</h3>
          <div className="grid gap-3 sm:grid-cols-7">
            {STAGES.map((st, idx) => {
              const done = currentIdx >= idx;
              return (
                <div key={st} className="flex flex-col items-center text-center">
                  <div
                    className={`flex h-9 w-9 items-center justify-center rounded-full border-2 ${
                      done
                        ? "border-emerald-500 bg-emerald-500 text-white"
                        : "border-slate-200 bg-white text-slate-300"
                    }`}
                  >
                    {done ? <CheckCircle2 className="h-5 w-5" /> : <PackageCheck className="h-4 w-4" />}
                  </div>
                  <span
                    className={`mt-2 text-[11px] font-bold ${
                      done ? "text-slate-900" : "text-slate-400"
                    }`}
                  >
                    {st}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Items & History */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
          <h3 className="mb-3 font-bold text-slate-900">Ordered Items</h3>
          <div className="space-y-2 text-sm">
            {order.items.map((it) => (
              <div key={it.id} className="flex justify-between">
                <span>
                  {it.quantity}× {it.item_name}
                </span>
                <span className="font-semibold">₹{it.total_price.toFixed(2)}</span>
              </div>
            ))}
            <div className="border-t border-slate-100 pt-2 font-extrabold flex justify-between">
              <span>Total Paid ({order.payment_method})</span>
              <span>₹{order.total_amount.toFixed(2)}</span>
            </div>
          </div>
        </div>

        <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
          <h3 className="mb-3 font-bold text-slate-900">Status Updates</h3>
          <div className="space-y-2.5">
            {order.status_history.map((h, i) => (
              <div key={i} className="border-l-2 border-plum-300 pl-3 text-xs">
                <p className="font-bold text-plum-900">{h.status}</p>
                <p className="text-slate-600">{h.note}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
