import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { authApi, tokenStore } from "../api/client";
import type { User } from "../api/types";

type AuthStatus = "loading" | "ready";

interface AuthContextValue {
  user: User | null;
  status: AuthStatus;
  isAdmin: boolean;
  isOrganizer: boolean;
  canManageEvents: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  requestPasswordReset: (email: string) => Promise<string>;
  resetPassword: (token: string, newPassword: string) => Promise<string>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  useEffect(() => {
    if (!tokenStore.getAccess() && !tokenStore.getRefresh()) {
      setStatus("ready");
      return;
    }

    let cancelled = false;
    authApi
      .me()
      .then((current) => {
        if (!cancelled) setUser(current);
      })
      .catch(() => {
        if (!cancelled) {
          tokenStore.clear();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setStatus("ready");
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    await authApi.login(email, password);
    setUser(await authApi.me());
  }, []);

  const signUp = useCallback(async (email: string, password: string) => {
    await authApi.register(email, password);
    await authApi.login(email, password);
    setUser(await authApi.me());
  }, []);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // Offline sign-out still clears the local session.
    } finally {
      setUser(null);
    }
  }, []);

  const requestPasswordReset = useCallback(async (email: string) => {
    const response = await authApi.forgotPassword(email);
    return response.message;
  }, []);

  const resetPassword = useCallback(async (token: string, newPassword: string) => {
    const response = await authApi.resetPassword(token, newPassword);
    return response.message;
  }, []);

  const value = useMemo<AuthContextValue>(() => {
    const isAdmin = user?.role === "admin";
    const isOrganizer = user?.role === "organizer";
    return {
      user,
      status,
      isAdmin,
      isOrganizer,
      canManageEvents: isAdmin || isOrganizer,
      signIn,
      signUp,
      signOut,
      requestPasswordReset,
      resetPassword,
    };
  }, [user, status, signIn, signUp, signOut, requestPasswordReset, resetPassword]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
