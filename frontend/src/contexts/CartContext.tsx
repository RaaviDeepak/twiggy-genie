import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { Cart } from "../types";
import { useAuth } from "./AuthContext";

interface CartContextType {
  cart: Cart | null;
  loading: boolean;
  refreshCart: () => Promise<void>;
  addToCart: (menuItemId: string, quantity?: number, replaceCart?: boolean) => Promise<void>;
  updateQuantity: (cartItemId: number, quantity: number) => Promise<void>;
  removeItem: (cartItemId: number) => Promise<void>;
  clearCart: () => Promise<void>;
}

const emptyCart: Cart = {
  restaurant_id: null,
  restaurant_name: null,
  items: [],
  pricing: {
    subtotal: 0,
    tax_amount: 0,
    delivery_fee: 0,
    discount_amount: 0,
    total_amount: 0,
    estimated_delivery_minutes: 0,
    requires_extra_confirmation: false,
  },
};

const CartContext = createContext<CartContextType | undefined>(undefined);

export const CartProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  const [cart, setCart] = useState<Cart | null>(emptyCart);
  const [loading, setLoading] = useState(false);

  const refreshCart = useCallback(async () => {
    if (!user) {
      setCart(emptyCart);
      return;
    }
    try {
      const res = await api.get<Cart>("/api/v1/cart");
      setCart(res.data);
    } catch {
      setCart(emptyCart);
    }
  }, [user]);

  useEffect(() => {
    refreshCart();
  }, [refreshCart]);

  const addToCart = async (menuItemId: string, quantity = 1, replaceCart = false) => {
    setLoading(true);
    try {
      const res = await api.post<Cart>(
        `/api/v1/cart/items?replace_cart=${replaceCart}`,
        { menu_item_id: menuItemId, quantity, customizations: "" }
      );
      setCart(res.data);
    } finally {
      setLoading(false);
    }
  };

  const updateQuantity = async (cartItemId: number, quantity: number) => {
    setLoading(true);
    try {
      const res = await api.patch<Cart>(`/api/v1/cart/items/${cartItemId}`, { quantity });
      setCart(res.data);
    } finally {
      setLoading(false);
    }
  };

  const removeItem = async (cartItemId: number) => {
    setLoading(true);
    try {
      const res = await api.delete<Cart>(`/api/v1/cart/items/${cartItemId}`);
      setCart(res.data);
    } finally {
      setLoading(false);
    }
  };

  const clearCart = async () => {
    setLoading(true);
    try {
      const res = await api.delete<Cart>("/api/v1/cart");
      setCart(res.data);
    } finally {
      setLoading(false);
    }
  };

  return (
    <CartContext.Provider
      value={{ cart, loading, refreshCart, addToCart, updateQuantity, removeItem, clearCart }}
    >
      {children}
    </CartContext.Provider>
  );
};

export const useCart = () => {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used inside CartProvider");
  return ctx;
};
