"use client";

import React, { useEffect, useState } from "react";
import { Building2, Plus, CheckCircle2, AlertCircle, Shield } from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";

interface TenantSummary {
  id: string;
  name: string;
  slug: string;
  domain?: string | null;
  industry: string;
  plan: string;
  is_active: boolean;
  member_count: number;
  document_count: number;
  question_count: number;
  created_at: string;
}

interface SuperAdminOverview {
  total_organizations: number;
  active_organizations: number;
  total_platform_users: number;
  total_platform_documents: number;
  total_platform_conversations: number;
  total_platform_messages: number;
  organizations: TenantSummary[];
}

export default function SuperAdminPage() {
  const [data, setData] = useState<SuperAdminOverview | null>(null);
  const [orgName, setOrgName] = useState("");
  const [domain, setDomain] = useState("");
  const [plan, setPlan] = useState("enterprise");
  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("Admin@2026!");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = async () => {
    try {
      const res = await apiFetch<SuperAdminOverview>("/super-admin/overview");
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Super Admin access required.");
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    try {
      await apiFetch("/super-admin/organizations", {
        method: "POST",
        body: JSON.stringify({
          name: orgName,
          domain,
          plan,
          admin_name: adminName,
          admin_email: adminEmail,
          admin_password: adminPassword,
        }),
      });
      setOrgName("");
      setDomain("");
      setAdminName("");
      setAdminEmail("");
      setMessage("New tenant organization and Company Admin provisioned.");
      await loadOverview();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to provision tenant.");
    }
  };

  const toggleTenantStatus = async (org: TenantSummary) => {
    try {
      await apiFetch(`/super-admin/organizations/${org.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !org.is_active }),
      });
      await loadOverview();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update tenant.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Platform Super Admin Console
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Multi-tenant SaaS governance, organization provisioning, and global telemetry. Private tenant document contents remain isolated.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-950 px-3 py-1 text-xs font-bold text-white">
            <Shield className="h-3.5 w-3.5 text-indigo-300" />
            SUPER ADMIN MODE
          </span>
        </div>

        {message && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4" />
            <span>{message}</span>
          </div>
        )}
        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
            <AlertCircle className="h-4 w-4" />
            <span>{error}</span>
          </div>
        )}

        {data && (
          <>
            <div className="mt-6 grid gap-4 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Tenant Organizations</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">
                  {data.total_organizations} ({data.active_organizations} active)
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Platform Users</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">
                  {data.total_platform_users}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Indexed Documents (Metadata Count)</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">
                  {data.total_platform_documents}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Total Platform Messages</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">
                  {data.total_platform_messages}
                </p>
              </div>
            </div>

            {/* Provision New Tenant Organization */}
            <form
              onSubmit={handleCreateTenant}
              className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Plus className="h-4 w-4 text-indigo-600" />
                Provision New Tenant Organization
              </h2>
              <div className="mt-3 grid gap-3 sm:grid-cols-6">
                <input
                  type="text"
                  required
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder="Organization Name"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <input
                  type="text"
                  value={domain}
                  onChange={(e) => setDomain(e.target.value)}
                  placeholder="Domain (company.com)"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <select
                  value={plan}
                  onChange={(e) => setPlan(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  <option value="enterprise">Enterprise Plan</option>
                  <option value="pro">Pro Plan</option>
                  <option value="free">Free Plan</option>
                </select>
                <input
                  type="text"
                  required
                  value={adminName}
                  onChange={(e) => setAdminName(e.target.value)}
                  placeholder="Initial Admin Name"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <input
                  type="email"
                  required
                  value={adminEmail}
                  onChange={(e) => setAdminEmail(e.target.value)}
                  placeholder="admin@tenant.com"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Create Tenant
                </button>
              </div>
            </form>

            {/* Tenant Directory Table */}
            <div className="mt-6 rounded-xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-100 bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Organization</th>
                    <th className="px-4 py-3">Plan</th>
                    <th className="px-4 py-3">Members</th>
                    <th className="px-4 py-3">Documents</th>
                    <th className="px-4 py-3">Questions Asked</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {data.organizations.map((o) => (
                    <tr key={o.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <Building2 className="h-4 w-4 text-indigo-600" />
                          <div>
                            <p className="font-semibold text-slate-900">{o.name}</p>
                            <p className="text-[11px] text-slate-400">
                              slug: {o.slug} {o.domain ? `• ${o.domain}` : ""}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 uppercase font-bold text-indigo-700">
                        {o.plan}
                      </td>
                      <td className="px-4 py-3">{o.member_count}</td>
                      <td className="px-4 py-3">{o.document_count}</td>
                      <td className="px-4 py-3">{o.question_count}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            o.is_active
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-red-50 text-red-700"
                          }`}
                        >
                          {o.is_active ? "Active" : "Suspended"}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={() => toggleTenantStatus(o)}
                          className="rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium hover:bg-slate-100"
                        >
                          {o.is_active ? "Suspend Tenant" : "Activate Tenant"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

