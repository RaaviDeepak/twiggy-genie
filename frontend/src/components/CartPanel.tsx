import React from "react";
import { useNavigate } from "react-router-dom";
import { Minus, Plus, ShoppingBag, Trash2, ArrowRight, Clock } from "lucide-react";
import { useCart } from "../contexts/CartContext";

export const CartPanel: React.FC = () => {
  const { cart, updateQuantity, removeItem, clearCart } = useCart();
  const navigate = useNavigate();

  const items = cart?.items || [];
  const pricing = cart?.pricing;

  return (
    <div className="flex h-full flex-col rounded-3xl border border-plum-100 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShoppingBag className="h-5 w-5 text-plum-700" />
          <h3 className="font-bold text-slate-900">Your Cart</h3>
        </div>
        {items.length > 0 && (
          <button
            onClick={clearCart}
            className="text-xs font-semibold text-slate-400 hover:text-red-600"
          >
            Clear
          </button>
        )}
      </div>

      {cart?.restaurant_name && (
        <div className="mb-3 rounded-2xl bg-plum-50/70 px-3.5 py-2 text-xs font-semibold text-plum-800">
          Ordering from {cart.restaurant_name}
        </div>
      )}

      {items.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center py-10 text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-cream text-saffron-500">
            <ShoppingBag className="h-7 w-7" />
          </div>
          <p className="text-sm font-semibold text-slate-700">Your cart is empty</p>
          <p className="mt-1 text-xs text-slate-400">
            Ask Genie for dishes or browse restaurants to add items.
          </p>
        </div>
      ) : (
        <>
          <div className="scrollbar-thin flex-1 space-y-3 overflow-y-auto pr-1">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex items-center gap-3 rounded-2xl border border-slate-100 bg-[#FFFBF5] p-2.5"
              >
                <img
                  src={item.image_url || "https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=200"}
                  alt={item.name}
                  className="h-12 w-12 rounded-xl object-cover"
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-slate-900">{item.name}</p>
                  <p className="text-xs text-slate-500">₹{item.unit_price.toFixed(0)} each</p>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => updateQuantity(item.id, item.quantity - 1)}
                    className="rounded-lg border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-50"
                  >
                    <Minus className="h-3 w-3" />
                  </button>
                  <span className="w-5 text-center text-xs font-bold">{item.quantity}</span>
                  <button
                    onClick={() => updateQuantity(item.id, item.quantity + 1)}
                    className="rounded-lg border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-50"
                  >
                    <Plus className="h-3 w-3" />
                  </button>
                  <button
                    onClick={() => removeItem(item.id)}
                    className="ml-1 rounded-lg p-1 text-slate-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          {pricing && (
            <div className="mt-4 space-y-2 border-t border-slate-100 pt-4 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span>₹{pricing.subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>GST (5%)</span>
                <span>₹{pricing.tax_amount.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Delivery Fee</span>
                <span>{pricing.delivery_fee === 0 ? "FREE" : `₹${pricing.delivery_fee.toFixed(2)}`}</span>
              </div>
              <div className="flex justify-between border-t border-slate-100 pt-2 text-base font-extrabold text-slate-900">
                <span>Total</span>
                <span>₹{pricing.total_amount.toFixed(2)}</span>
              </div>
              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                <Clock className="h-3.5 w-3.5 text-saffron-500" />
                <span>Est. delivery in {pricing.estimated_delivery_minutes} mins</span>
              </div>

              <button
                onClick={() => navigate("/checkout")}
                className="mt-2 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-saffron-500 to-saffron-600 py-3 text-sm font-bold text-white shadow-md shadow-saffron-500/20 transition hover:opacity-95"
              >
                Proceed to Checkout
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
};
