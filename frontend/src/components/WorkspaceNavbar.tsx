"use client";

import React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Sparkles,
  MessageSquare,
  FolderKanban,
  BarChart3,
  Users,
  ThumbsUp,
  Settings,
  Building2,
  LogOut,
  Headset,
  UploadCloud,
  Lock,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export function WorkspaceNavbar() {
  const { user, logout, switchOrganization } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const isCompanyAdmin =
    !!user &&
    (user.active_role === "COMPANY_ADMIN" ||
      user.active_role === "SUPER_ADMIN" ||
      user.is_super_admin);

  const navItems = [
    {
      href: "/chat",
      label: "AI Assistant",
      icon: MessageSquare,
      show: true,
    },
    {
      href: "/admin/documents",
      label: "Upload Sumber",
      icon: FolderKanban,
      show: isCompanyAdmin,
    },
    {
      href: "/admin/escalations",
      label: "Eskalasi",
      icon: Headset,
      show: isCompanyAdmin,
    },
    {
      href: "/admin",
      label: "Analytics",
      icon: BarChart3,
      show: isCompanyAdmin,
    },
    {
      href: "/admin/users",
      label: "Tim & Role",
      icon: Users,
      show: isCompanyAdmin,
    },
    {
      href: "/admin/feedback",
      label: "Feedback",
      icon: ThumbsUp,
      show: isCompanyAdmin,
    },
    {
      href: "/admin/settings",
      label: "Settings",
      icon: Settings,
      show: isCompanyAdmin,
    },
    {
      href: "/super-admin",
      label: "Super Admin",
      icon: Building2,
      show: !!user?.is_super_admin,
    },
  ];

  const handleLogout = async () => {
    await logout();
    router.push("/chat");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-[1600px] items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-5">
          <Link href="/chat" className="group flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-sm transition-transform group-hover:scale-105">
              <Sparkles className="h-4 w-4 text-indigo-100" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-extrabold tracking-tight text-slate-900">
                  Nusantara<span className="text-indigo-600">AI</span>
                </span>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200/80 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  Online
                </span>
              </div>
              <p className="text-[10px] font-medium text-slate-400 leading-none mt-0.5">
                {user?.active_organization_name || "Enterprise Knowledge Assistant"}
              </p>
            </div>
          </Link>

          {isCompanyAdmin && (
            <nav className="hidden items-center gap-1 rounded-xl bg-slate-100/80 p-1 md:flex">
              {navItems
                .filter((item) => item.show)
                .map((item) => {
                  const Icon = item.icon;
                  const active =
                    item.href === "/admin"
                      ? pathname === "/admin"
                      : pathname.startsWith(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-all ${
                        active
                          ? "bg-white text-indigo-700 shadow-sm"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {item.label}
                    </Link>
                  );
                })}
            </nav>
          )}
        </div>

        <div className="flex items-center gap-2.5">
          {user ? (
            <>
              {user.memberships && user.memberships.length > 1 && (
                <select
                  aria-label="Switch active organization"
                  value={user.active_organization_id || ""}
                  onChange={(e) => switchOrganization(e.target.value)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
                >
                  {user.memberships.map((m) => (
                    <option key={m.organization_id} value={m.organization_id}>
                      {m.organization_name} ({m.role})
                    </option>
                  ))}
                </select>
              )}

              <div className="hidden text-right sm:block">
                <p className="text-xs font-bold text-slate-800 leading-none">
                  {user.full_name}
                </p>
                <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-600">
                  {user.active_role.replace("_", " ")}
                </p>
              </div>

              <button
                onClick={handleLogout}
                title="Keluar Mode Admin"
                className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:border-red-200 hover:bg-red-50 hover:text-red-700 transition-colors"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Keluar</span>
              </button>
            </>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:border-indigo-300 hover:bg-indigo-50/50 hover:text-indigo-700 transition-all"
            >
              <UploadCloud className="h-3.5 w-3.5 text-indigo-600" />
              <span>Admin / Upload Sumber</span>
              <Lock className="h-3 w-3 text-slate-400" />
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
