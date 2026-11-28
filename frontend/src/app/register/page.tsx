"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, AlertCircle, Building2, KeyRound } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"create_org" | "invite">("create_org");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [orgName, setOrgName] = useState("");
  const [inviteToken, setInviteToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register({
        email,
        full_name: fullName,
        password,
        organization_name: mode === "create_org" ? orgName : undefined,
        invitation_token: mode === "invite" ? inviteToken : undefined,
      });
      router.push("/chat");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-slate-50 px-4 py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <Link href="/" className="flex items-center justify-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-950 text-white">
            <ShieldCheck className="h-5 w-5 text-indigo-300" />
          </div>
          <span className="text-xl font-bold tracking-tight text-slate-900">
            Enterprise<span className="text-indigo-600">AI</span>
          </span>
        </Link>
        <h2 className="mt-4 text-center text-2xl font-bold text-slate-900">
          Create your enterprise account
        </h2>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-7 shadow-sm sm:px-8">
          <div className="mb-5 grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setMode("create_org")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-2 transition-colors ${
                mode === "create_org"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-600"
              }`}
            >
              <Building2 className="h-3.5 w-3.5" />
              New Organization
            </button>
            <button
              type="button"
              onClick={() => setMode("invite")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-2 transition-colors ${
                mode === "invite"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-600"
              }`}
            >
              <KeyRound className="h-3.5 w-3.5" />
              Have Invite Token
            </button>
          </div>

          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Full Name
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
                placeholder="Dewi Sartika"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Work Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
                placeholder="dewi@company.co.id"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Password (min. 8 characters)
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
                placeholder="••••••••"
              />
            </div>

            {mode === "create_org" ? (
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Company / Organization Name
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
                  placeholder="PT Garuda Logistik Nusantara"
                />
              </div>
            ) : (
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Organization Invitation Token
                </label>
                <input
                  type="text"
                  required
                  value={inviteToken}
                  onChange={(e) => setInviteToken(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:border-indigo-600 focus:outline-none"
                  placeholder="Paste invitation token from Company Admin"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting
                ? "Creating Workspace..."
                : mode === "create_org"
                ? "Create Organization & Admin Account"
                : "Accept Invitation & Join"}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-600">
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-semibold text-indigo-600 hover:text-indigo-800"
            >
              Sign In
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

