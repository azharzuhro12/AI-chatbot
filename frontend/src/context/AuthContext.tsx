"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import {
  apiFetch,
  clearStoredSession,
  getStoredToken,
  setStoredSession,
} from "@/lib/api";
import { AuthTokenResponse, UserProfile } from "@/types/api";

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserProfile>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    organization_name?: string;
    invitation_token?: string;
  }) => Promise<UserProfile>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  switchOrganization: (orgId: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshUser = async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await apiFetch<UserProfile>("/users/me");
      setUser(profile);
    } catch {
      clearStoredSession();
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  const login = async (email: string, password: string): Promise<UserProfile> => {
    const res = await apiFetch<AuthTokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredSession(
      res.access_token,
      res.refresh_token,
      res.user.active_organization_id
    );
    setUser(res.user);
    return res.user;
  };

  const register = async (payload: {
    email: string;
    full_name: string;
    password: string;
    organization_name?: string;
    invitation_token?: string;
  }): Promise<UserProfile> => {
    const res = await apiFetch<AuthTokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredSession(
      res.access_token,
      res.refresh_token,
      res.user.active_organization_id
    );
    setUser(res.user);
    return res.user;
  };

  const logout = async () => {
    try {
      const rt =
        typeof window !== "undefined"
          ? localStorage.getItem("eaic_refresh_token")
          : null;
      await apiFetch("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: rt || "" }),
      });
    } catch {
      // ignore logout error
    } finally {
      clearStoredSession();
      setUser(null);
    }
  };

  const switchOrganization = async (orgId: string) => {
    if (typeof window !== "undefined") {
      localStorage.setItem("eaic_active_org_id", orgId);
    }
    await refreshUser();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
        refreshUser,
        switchOrganization,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}

