"use client";

import React, { useEffect, useState } from "react";
import {
  UserPlus,
  Mail,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Copy,
} from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";
import { InvitationItem, OrganizationMemberItem } from "@/types/api";

export default function UsersAdminPage() {
  const [members, setMembers] = useState<OrganizationMemberItem[]>([]);
  const [invitations, setInvitations] = useState<InvitationItem[]>([]);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("Employee@2026!");
  const [roleName, setRoleName] = useState<"EMPLOYEE" | "COMPANY_ADMIN">("EMPLOYEE");
  const [department, setDepartment] = useState("Engineering");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<"EMPLOYEE" | "COMPANY_ADMIN">("EMPLOYEE");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [mList, iList] = await Promise.all([
        apiFetch<OrganizationMemberItem[]>("/organizations/members"),
        apiFetch<InvitationItem[]>("/organizations/invitations"),
      ]);
      setMembers(mList);
      setInvitations(iList);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load members.");
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiFetch("/organizations/members", {
        method: "POST",
        body: JSON.stringify({
          email,
          full_name: fullName,
          password,
          role_name: roleName,
          department,
        }),
      });
      setEmail("");
      setFullName("");
      setMessage("Team member account created and added to organization.");
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not add member.");
    }
  };

  const handleCreateInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const inv = await apiFetch<InvitationItem>("/organizations/invitations", {
        method: "POST",
        body: JSON.stringify({
          email: inviteEmail,
          role_name: inviteRole,
          department: "General",
        }),
      });
      setInviteEmail("");
      setMessage(`Invitation token generated for ${inv.email}: ${inv.token}`);
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not create invitation.");
    }
  };

  const handleChangeRole = async (
    memberId: string,
    nextRole: "EMPLOYEE" | "COMPANY_ADMIN"
  ) => {
    try {
      await apiFetch(`/organizations/members/${memberId}`, {
        method: "PATCH",
        body: JSON.stringify({ role_name: nextRole }),
      });
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update role.");
    }
  };

  const handleToggleActive = async (member: OrganizationMemberItem) => {
    try {
      await apiFetch(`/organizations/members/${member.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !member.is_active }),
      });
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update status.");
    }
  };

  const handleRemove = async (memberId: string) => {
    try {
      await apiFetch(`/organizations/members/${memberId}`, { method: "DELETE" });
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to remove member.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-7xl px-6 py-8">
        <h1 className="text-2xl font-bold text-slate-900">
          Team Members &amp; Role-Based Access Control
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          Provision employee accounts, generate invitation tokens, and manage role permissions.
        </p>

        {message && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span className="font-mono">{message}</span>
          </div>
        )}
        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          {/* Direct Member Provisioning */}
          <form
            onSubmit={handleAddMember}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
          >
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <UserPlus className="h-4 w-4 text-indigo-600" />
              Create &amp; Add Employee Directly
            </h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Full Name (e.g. Andi Pratama)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email (andi@company.com)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="text"
                required
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="Department"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <select
                value={roleName}
                onChange={(e) =>
                  setRoleName(e.target.value as "EMPLOYEE" | "COMPANY_ADMIN")
                }
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
              >
                <option value="EMPLOYEE">EMPLOYEE</option>
                <option value="COMPANY_ADMIN">COMPANY_ADMIN</option>
              </select>
            </div>
            <div className="flex items-center gap-3">
              <input
                type="text"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Initial Password"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
              />
              <button
                type="submit"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Create Account
              </button>
            </div>
          </form>

          {/* Generate Invitation Token */}
          <form
            onSubmit={handleCreateInvite}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
          >
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Mail className="h-4 w-4 text-indigo-600" />
              Generate Self-Registration Invitation Token
            </h2>
            <p className="text-xs text-slate-500">
              Employees can use the generated token on the `/register` page to join your workspace.
            </p>
            <div className="flex flex-wrap gap-2">
              <input
                type="email"
                required
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                placeholder="employee@company.com"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <select
                value={inviteRole}
                onChange={(e) =>
                  setInviteRole(e.target.value as "EMPLOYEE" | "COMPANY_ADMIN")
                }
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
              >
                <option value="EMPLOYEE">EMPLOYEE</option>
                <option value="COMPANY_ADMIN">COMPANY_ADMIN</option>
              </select>
              <button
                type="submit"
                className="rounded-lg bg-indigo-950 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-900"
              >
                Generate Token
              </button>
            </div>

            {invitations.length > 0 && (
              <div className="pt-2">
                <p className="text-[11px] font-semibold text-slate-500">
                  Recent Invitations:
                </p>
                <div className="mt-1.5 max-h-28 overflow-y-auto divide-y divide-slate-100 text-xs">
                  {invitations.map((inv) => (
                    <div
                      key={inv.id}
                      className="flex items-center justify-between py-1.5"
                    >
                      <span className="truncate max-w-[180px]">
                        {inv.email} ({inv.status})
                      </span>
                      <button
                        type="button"
                        onClick={() => navigator.clipboard.writeText(inv.token)}
                        className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-700 hover:bg-indigo-50"
                      >
                        <Copy className="h-3 w-3" />
                        {inv.token.slice(0, 14)}...
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </form>
        </div>

        {/* Members Directory Table */}
        <div className="mt-6 rounded-xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Member</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {members.map((m) => (
                <tr key={m.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900">{m.full_name}</p>
                    <p className="text-[11px] text-slate-400">{m.email}</p>
                  </td>
                  <td className="px-4 py-3">{m.department || "General"}</td>
                  <td className="px-4 py-3">
                    {m.role_name === "SUPER_ADMIN" ? (
                      <span className="rounded bg-indigo-950 px-2 py-0.5 text-[10px] font-bold text-white">
                        SUPER_ADMIN
                      </span>
                    ) : (
                      <select
                        value={m.role_name}
                        onChange={(e) =>
                          handleChangeRole(
                            m.id,
                            e.target.value as "EMPLOYEE" | "COMPANY_ADMIN"
                          )
                        }
                        className="rounded border border-slate-200 bg-white px-2 py-1 text-xs font-semibold text-indigo-700"
                      >
                        <option value="EMPLOYEE">EMPLOYEE</option>
                        <option value="COMPANY_ADMIN">COMPANY_ADMIN</option>
                      </select>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                        m.is_active
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {m.is_active ? "Active" : "Suspended"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        onClick={() => handleToggleActive(m)}
                        className="rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium hover:bg-slate-100"
                      >
                        {m.is_active ? "Deactivate" : "Activate"}
                      </button>
                      <button
                        onClick={() => handleRemove(m.id)}
                        className="rounded border border-slate-200 p-1 text-slate-500 hover:bg-red-50 hover:text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}

