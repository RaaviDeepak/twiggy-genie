import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { UserProfile } from "../types";

interface AuthContextType {
  user: UserProfile | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    phone?: string;
    default_city?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("twiggy_token"));
  const [loading, setLoading] = useState<boolean>(true);

  const refreshProfile = async () => {
    const saved = localStorage.getItem("twiggy_token");
    if (!saved) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<UserProfile>("/api/v1/auth/me");
      setUser(res.data);
    } catch {
      localStorage.removeItem("twiggy_token");
      localStorage.removeItem("twiggy_refresh_token");
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshProfile();
  }, [token]);

  const login = async (email: string, password: string) => {
    const res = await api.post("/api/v1/auth/login", { email, password });
    localStorage.setItem("twiggy_token", res.data.access_token);
    if (res.data.refresh_token) {
      localStorage.setItem("twiggy_refresh_token", res.data.refresh_token);
    }
    setToken(res.data.access_token);
    setUser(res.data.user);
  };

  const register = async (payload: {
    email: string;
    full_name: string;
    password: string;
    phone?: string;
    default_city?: string;
  }) => {
    const res = await api.post("/api/v1/auth/register", payload);
    localStorage.setItem("twiggy_token", res.data.access_token);
    if (res.data.refresh_token) {
      localStorage.setItem("twiggy_refresh_token", res.data.refresh_token);
    }
    setToken(res.data.access_token);
    setUser(res.data.user);
  };

  const logout = async () => {
    const rt = localStorage.getItem("twiggy_refresh_token");
    if (rt) {
      try {
        await api.post("/api/v1/auth/logout", { refresh_token: rt });
      } catch {}
    }
    localStorage.removeItem("twiggy_token");
    localStorage.removeItem("twiggy_refresh_token");
    setToken(null);
    setUser(null);
  };

  const logoutAll = async () => {
    try {
      await api.post("/api/v1/auth/logout-all");
    } catch {}
    localStorage.removeItem("twiggy_token");
    localStorage.removeItem("twiggy_refresh_token");
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, token, loading, login, register, logout, logoutAll, refreshProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
};
