import React, { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Sparkles, ShoppingBag, Compass, PackageCheck, User, LogOut, Menu, X, Shield } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useCart } from "../contexts/CartContext";
import { AuthModal } from "./AuthModal";

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const { cart } = useCart();
  const location = useLocation();
  const [authOpen, setAuthOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const itemCount = cart?.items.reduce((sum, i) => sum + i.quantity, 0) || 0;

  const navLinks = [
    { to: "/chat", label: "Genie AI", icon: Sparkles },
    { to: "/restaurants", label: "Restaurants", icon: Compass },
    { to: "/orders", label: "Orders", icon: PackageCheck },
    { to: "/profile", label: "Profile", icon: User },
    ...(user && (user.role === "platform_admin" || user.role === "restaurant_admin")
      ? [{ to: "/admin", label: "Admin", icon: Shield }]
      : []),
  ];

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-plum-100/80 bg-[#FFFBF5]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-plum-700 to-saffron-500 text-white shadow-md shadow-plum-700/20 transition-transform group-hover:scale-105">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-extrabold tracking-tight text-plum-900">Twiggy</span>
              <span className="ml-1 text-lg font-extrabold tracking-tight text-saffron-600">Genie</span>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            {navLinks.map(({ to, label, icon: Icon }) => {
              const active = location.pathname.startsWith(to);
              return (
                <Link
                  key={to}
                  to={to}
                  className={`flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition-colors ${
                    active
                      ? "bg-plum-100 text-plum-800"
                      : "text-slate-600 hover:bg-plum-50 hover:text-plum-800"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/checkout"
              className="relative flex items-center gap-2 rounded-xl border border-saffron-200 bg-saffron-50 px-3.5 py-2 text-sm font-semibold text-saffron-700 transition hover:bg-saffron-100"
            >
              <ShoppingBag className="h-4 w-4" />
              <span className="hidden sm:inline">Cart</span>
              {itemCount > 0 && (
                <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-saffron-600 px-1.5 text-xs font-bold text-white">
                  {itemCount}
                </span>
              )}
            </Link>

            {user ? (
              <div className="hidden items-center gap-2 sm:flex">
                <span className="text-sm font-medium text-slate-700">Hi, {user.full_name.split(" ")[0]}</span>
                <button
                  onClick={logout}
                  title="Sign out"
                  className="rounded-xl p-2 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => setAuthOpen(true)}
                className="rounded-xl bg-plum-700 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-plum-800"
              >
                Sign In
              </button>
            )}

            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              className="rounded-xl p-2 text-slate-600 md:hidden"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="border-t border-plum-100 bg-white px-4 py-3 md:hidden">
            <div className="flex flex-col gap-1">
              {navLinks.map(({ to, label, icon: Icon }) => (
                <Link
                  key={to}
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-plum-50"
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </Link>
              ))}
              {!user && (
                <button
                  onClick={() => {
                    setMobileOpen(false);
                    setAuthOpen(true);
                  }}
                  className="mt-2 w-full rounded-xl bg-plum-700 py-2 text-sm font-semibold text-white"
                >
                  Sign In / Register
                </button>
              )}
            </div>
          </div>
        )}
      </header>
      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
    </>
  );
};
