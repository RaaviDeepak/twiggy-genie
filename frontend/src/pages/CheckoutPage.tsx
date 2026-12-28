import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CreditCard, MapPin, ShieldCheck, AlertTriangle, Tag } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { useCart } from "../contexts/CartContext";
import { AuthModal } from "../components/AuthModal";
import type { PricingBreakdown } from "../types";

export const CheckoutPage: React.FC = () => {
  const { user } = useAuth();
  const { cart, refreshCart } = useCart();
  const navigate = useNavigate();

  const [selectedAddressId, setSelectedAddressId] = useState<number | undefined>(undefined);
  const [customAddress, setCustomAddress] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("UPI_MOCK");
  const [notes, setNotes] = useState("");
  const [couponInput, setCouponInput] = useState("");
  const [appliedCoupon, setAppliedCoupon] = useState<string | null>(null);
  const [couponMsg, setCouponMsg] = useState("");
  const [couponPricing, setCouponPricing] = useState<PricingBreakdown | null>(null);

  const [confirmed, setConfirmed] = useState(false);
  const [confirmedOver2000, setConfirmedOver2000] = useState(false);
  const [error, setError] = useState("");
  const [placing, setPlacing] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);

  useEffect(() => {
    if (user?.addresses?.length) {
      const def = user.addresses.find((a) => a.is_default) || user.addresses[0];
      setSelectedAddressId(def.id);
    }
  }, [user]);

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <h2 className="text-2xl font-extrabold text-plum-900">Sign in to Checkout</h2>
        <p className="mt-2 text-sm text-slate-600">Please sign in to review your cart and place an order.</p>
        <button
          onClick={() => setAuthOpen(true)}
          className="mt-5 rounded-2xl bg-plum-700 px-6 py-3 text-sm font-bold text-white"
        >
          Sign In
        </button>
        <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
      </div>
    );
  }

  const items = cart?.items || [];
  const pricing = couponPricing || cart?.pricing;

  const handleApplyCoupon = async () => {
    setError("");
    setCouponMsg("");
    if (!couponInput.trim()) return;
    try {
      const res = await api.post("/api/v1/cart/coupon/validate", { code: couponInput.trim() });
      setAppliedCoupon(res.data.code);
      setCouponPricing(res.data.pricing);
      setCouponMsg(res.data.message);
    } catch (err: any) {
      setAppliedCoupon(null);
      setCouponPricing(null);
      setError(err?.response?.data?.detail || "Invalid coupon");
    }
  };

  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!confirmed) {
      setError("Please check the explicit order confirmation box.");
      return;
    }
    if (pricing?.requires_extra_confirmation && !confirmedOver2000) {
      setError("Orders above ₹2,000 require explicit high-value confirmation.");
      return;
    }
    setPlacing(true);
    try {
      const idempotencyKey = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
      const res = await api.post(
        "/api/v1/orders",
        {
          confirmed: true,
          confirmed_over_2000: confirmedOver2000,
          address_id: customAddress.trim() ? null : selectedAddressId,
          delivery_address: customAddress.trim() || null,
          coupon_code: appliedCoupon,
          idempotency_key: idempotencyKey,
          payment_method: paymentMethod,
          notes,
        },
        { headers: { "Idempotency-Key": idempotencyKey } }
      );
      await refreshCart();
      navigate(`/orders/${res.data.id}`);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to place order");
    } finally {
      setPlacing(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="mb-6 text-2xl font-extrabold text-plum-900">Checkout</h1>

      {items.length === 0 ? (
        <div className="rounded-3xl border border-plum-100 bg-white p-10 text-center shadow-sm">
          <p className="text-base font-bold text-slate-700">Your cart is empty.</p>
          <button
            onClick={() => navigate("/chat")}
            className="mt-4 rounded-2xl bg-plum-700 px-5 py-2.5 text-sm font-bold text-white"
          >
            Ask Genie for Recommendations
          </button>
        </div>
      ) : (
        <form onSubmit={handlePlaceOrder} className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-7">
            <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center gap-2 font-bold text-plum-900">
                <MapPin className="h-5 w-5 text-saffron-500" />
                Delivery Address
              </div>
              <div className="space-y-2">
                {user.addresses.map((addr) => (
                  <label
                    key={addr.id}
                    className={`flex cursor-pointer items-start gap-3 rounded-2xl border p-3 text-sm transition ${
                      selectedAddressId === addr.id && !customAddress
                        ? "border-plum-600 bg-plum-50/50"
                        : "border-slate-200"
                    }`}
                  >
                    <input
                      type="radio"
                      name="addr"
                      checked={selectedAddressId === addr.id && !customAddress}
                      onChange={() => {
                        setSelectedAddressId(addr.id);
                        setCustomAddress("");
                      }}
                      className="mt-1"
                    />
                    <div>
                      <p className="font-bold text-slate-900">{addr.label}</p>
                      <p className="text-xs text-slate-600">
                        {addr.address_line}, {addr.city} {addr.pincode ? `- ${addr.pincode}` : ""}
                      </p>
                    </div>
                  </label>
                ))}
              </div>
              <div className="mt-3">
                <input
                  value={customAddress}
                  onChange={(e) => setCustomAddress(e.target.value)}
                  placeholder="Or enter a custom delivery address..."
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-plum-600 focus:outline-none"
                />
              </div>
            </div>

            <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2 font-bold text-plum-900">
                  <CreditCard className="h-5 w-5 text-saffron-500" />
                  Payment Method
                </div>
                <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
                  Mock Payment
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { id: "UPI_MOCK", label: "UPI (Mock)" },
                  { id: "CARD_MOCK", label: "Card (Mock)" },
                  { id: "COD_MOCK", label: "Cash on Delivery" },
                ].map((pm) => (
                  <button
                    type="button"
                    key={pm.id}
                    onClick={() => setPaymentMethod(pm.id)}
                    className={`rounded-2xl border py-2.5 text-xs font-bold transition ${
                      paymentMethod === pm.id
                        ? "border-plum-700 bg-plum-50 text-plum-800"
                        : "border-slate-200 text-slate-600"
                    }`}
                  >
                    {pm.label}
                  </button>
                ))}
              </div>

              <div className="mt-4">
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Delivery Instructions (Optional)
                </label>
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g. Leave at security gate"
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
              <h3 className="font-bold text-plum-900">Order Summary · {cart?.restaurant_name}</h3>
              <div className="mt-3 space-y-2 border-b border-slate-100 pb-3 text-sm">
                {items.map((it) => (
                  <div key={it.id} className="flex justify-between text-slate-700">
                    <span>
                      {it.quantity}× {it.name}
                    </span>
                    <span className="font-semibold">₹{it.line_total.toFixed(2)}</span>
                  </div>
                ))}
              </div>

              {/* Coupon */}
              <div className="mt-3 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <Tag className="h-4 w-4 text-plum-600" />
                  <input
                    value={couponInput}
                    onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                    placeholder="Coupon (e.g. GENIE50, SPICY20)"
                    className="flex-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={handleApplyCoupon}
                    className="rounded-xl bg-plum-100 px-3 py-1.5 text-xs font-bold text-plum-800 hover:bg-plum-200"
                  >
                    Apply
                  </button>
                </div>
                {couponMsg && <p className="mt-1.5 text-xs font-semibold text-emerald-600">{couponMsg}</p>}
              </div>

              {pricing && (
                <div className="mt-3 space-y-1.5 text-sm">
                  <div className="flex justify-between text-slate-600">
                    <span>Subtotal</span>
                    <span>₹{pricing.subtotal.toFixed(2)}</span>
                  </div>
                  {pricing.discount_amount > 0 && (
                    <div className="flex justify-between text-emerald-600 font-semibold">
                      <span>Discount ({appliedCoupon})</span>
                      <span>-₹{pricing.discount_amount.toFixed(2)}</span>
                    </div>
                  )}
                  <div className="flex justify-between text-slate-600">
                    <span>GST (5%)</span>
                    <span>₹{pricing.tax_amount.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Delivery Fee</span>
                    <span>{pricing.delivery_fee === 0 ? "FREE" : `₹${pricing.delivery_fee.toFixed(2)}`}</span>
                  </div>
                  <div className="flex justify-between border-t border-slate-100 pt-2 text-base font-extrabold text-slate-900">
                    <span>Total Payable</span>
                    <span>₹{pricing.total_amount.toFixed(2)}</span>
                  </div>
                </div>
              )}

              <div className="mt-4 space-y-2.5">
                <label className="flex cursor-pointer items-start gap-2 rounded-2xl bg-plum-50/70 p-3 text-xs font-medium text-plum-900">
                  <input
                    type="checkbox"
                    checked={confirmed}
                    onChange={(e) => setConfirmed(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>I explicitly confirm placing this order and the items listed above.</span>
                </label>

                {pricing?.requires_extra_confirmation && (
                  <label className="flex cursor-pointer items-start gap-2 rounded-2xl bg-amber-50 p-3 text-xs font-semibold text-amber-900">
                    <input
                      type="checkbox"
                      checked={confirmedOver2000}
                      onChange={(e) => setConfirmedOver2000(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span className="flex items-center gap-1">
                      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
                      Order exceeds ₹2,000. I confirm this high-value order.
                    </span>
                  </label>
                )}
              </div>

              {error && (
                <div className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={placing}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-plum-700 to-saffron-500 py-3.5 text-sm font-bold text-white shadow-md transition hover:opacity-95 disabled:opacity-60"
              >
                <ShieldCheck className="h-4 w-4" />
                {placing ? "Placing Order..." : "Confirm & Place Order"}
              </button>
            </div>
          </div>
        </form>
      )}
    </div>
  );
};
