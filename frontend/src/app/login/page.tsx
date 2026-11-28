"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, Lock, Mail, AlertCircle, Sparkles } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const DEMO_ACCOUNTS = [
  {
    label: "Employee (Nusantara Tech)",
    email: "budi.santoso@nusantaratech.co.id",
    password: "Employee@2026!",
    roleBadge: "EMPLOYEE",
  },
  {
    label: "Company Admin (Nusantara Tech)",
    email: "admin@nusantaratech.co.id",
    password: "Admin@2026!",
    roleBadge: "COMPANY_ADMIN",
  },
  {
    label: "Tenant 2 Admin (Global FinServe)",
    email: "admin@globalfinserve.com",
    password: "Admin@2026!",
    roleBadge: "TENANT 2",
  },
  {
    label: "Platform Super Admin",
    email: "superadmin@enterprise-ai.com",
    password: "SuperAdmin@2026!",
    roleBadge: "SUPER_ADMIN",
  },
];

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("budi.santoso@nusantaratech.co.id");
  const [password, setPassword] = useState("Employee@2026!");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const profile = await login(email, password);
      if (profile.active_role === "COMPANY_ADMIN" || profile.active_role === "SUPER_ADMIN") {
        router.push("/admin/documents");
      } else {
        router.push("/chat");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPass: string) => {
    setEmail(demoEmail);
    setPassword(demoPass);
    setError(null);
    setSubmitting(true);
    try {
      const profile = await login(demoEmail, demoPass);
      if (profile.active_role === "COMPANY_ADMIN" || profile.active_role === "SUPER_ADMIN") {
        router.push("/admin/documents");
      } else {
        router.push("/chat");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-slate-50 px-4 py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <Link href="/" className="flex items-center justify-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-950 text-white shadow-sm">
            <ShieldCheck className="h-5 w-5 text-indigo-300" />
          </div>
          <span className="text-xl font-bold tracking-tight text-slate-900">
            Enterprise<span className="text-indigo-600">AI</span>
          </span>
        </Link>
        <h2 className="mt-4 text-center text-2xl font-bold text-slate-900">
          Sign in to your company workspace
        </h2>
        <p className="mt-1 text-center text-xs text-slate-500">
          Access your organization&apos;s verified AI knowledge assistant
        </p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-7 shadow-sm sm:px-8">
          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Work Email Address
              </label>
              <div className="relative mt-1">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-indigo-600 focus:outline-none"
                  placeholder="name@company.com"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="block text-xs font-semibold text-slate-700">
                  Password
                </label>
                <Link
                  href="/forgot-password"
                  className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
                >
                  Forgot password?
                </Link>
              </div>
              <div className="relative mt-1">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-indigo-600 focus:outline-none"
                  placeholder="••••••••"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60 transition-colors"
            >
              {submitting ? "Authenticating..." : "Sign In"}
            </button>
          </form>

          {/* 1-Click Role Switcher for Testing */}
          <div className="mt-6 border-t border-slate-100 pt-5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
              <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
              <span>Quick-Sign In Demo Accounts (1-Click):</span>
            </div>
            <div className="mt-2.5 grid grid-cols-1 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => quickLogin(acc.email, acc.password)}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs hover:border-indigo-300 hover:bg-indigo-50/50 transition-colors"
                >
                  <div>
                    <p className="font-semibold text-slate-800">{acc.label}</p>
                    <p className="text-[11px] text-slate-500">{acc.email}</p>
                  </div>
                  <span className="rounded bg-white px-2 py-0.5 text-[10px] font-bold text-indigo-700 border border-slate-200">
                    {acc.roleBadge}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <p className="mt-5 text-center text-xs text-slate-600">
            Setting up a new company workspace or joining with an invite?{" "}
            <Link
              href="/register"
              className="font-semibold text-indigo-600 hover:text-indigo-800"
            >
              Register here
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

