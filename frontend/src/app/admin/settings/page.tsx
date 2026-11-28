"use client";

import React, { useEffect, useState } from "react";
import { Settings, ShieldAlert, CheckCircle2, AlertCircle } from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";
import { AuditLogItem, OrganizationDetail } from "@/types/api";

export default function AdminSettingsAndAuditPage() {
  const [org, setOrg] = useState<OrganizationDetail | null>(null);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [name, setName] = useState("");
  const [chunkSize, setChunkSize] = useState(600);
  const [chunkOverlap, setChunkOverlap] = useState(100);
  const [topK, setTopK] = useState(4);
  const [simThreshold, setSimThreshold] = useState(0.16);
  const [allowEmpUpload, setAllowEmpUpload] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [o, l] = await Promise.all([
        apiFetch<OrganizationDetail>("/organizations/current"),
        apiFetch<AuditLogItem[]>("/admin/audit-logs"),
      ]);
      setOrg(o);
      setName(o.name);
      setChunkSize(o.chunk_size);
      setChunkOverlap(o.chunk_overlap);
      setTopK(o.top_k);
      setSimThreshold(o.similarity_threshold);
      setAllowEmpUpload(o.allow_employee_upload);
      setLogs(l);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load settings.");
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    try {
      await apiFetch("/organizations/current", {
        method: "PATCH",
        body: JSON.stringify({
          name,
          chunk_size: Number(chunkSize),
          chunk_overlap: Number(chunkOverlap),
          top_k: Number(topK),
          similarity_threshold: Number(simThreshold),
          allow_employee_upload: allowEmpUpload,
        }),
      });
      setMessage("Organization RAG parameters and security policies updated.");
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-7xl px-6 py-8">
        <h1 className="text-2xl font-bold text-slate-900">
          Organization RAG Configuration &amp; Security Audit Trail
        </h1>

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

        <div className="mt-6 grid gap-6 lg:grid-cols-12">
          {/* RAG & Workspace Policy Form */}
          <form
            onSubmit={handleSave}
            className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4 lg:col-span-5"
          >
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Settings className="h-4 w-4 text-indigo-600" />
              RAG Pipeline &amp; Policy Parameters
            </h2>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Organization Name
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Chunk Size (chars)
                </label>
                <input
                  type="number"
                  min={150}
                  max={2500}
                  value={chunkSize}
                  onChange={(e) => setChunkSize(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Chunk Overlap (chars)
                </label>
                <input
                  type="number"
                  min={0}
                  max={600}
                  value={chunkOverlap}
                  onChange={(e) => setChunkOverlap(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Retrieval Top-K Chunks
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Similarity Threshold
                </label>
                <input
                  type="number"
                  step="0.01"
                  min={0.05}
                  max={0.9}
                  value={simThreshold}
                  onChange={(e) => setSimThreshold(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <label className="flex items-center gap-2.5 pt-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={allowEmpUpload}
                onChange={(e) => setAllowEmpUpload(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600"
              />
              Allow regular Employees to upload documents to Knowledge Base
            </label>

            <button
              type="submit"
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Save Workspace Configuration
            </button>
          </form>

          {/* Immutable Audit Log Stream */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-7">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <ShieldAlert className="h-4 w-4 text-indigo-600" />
              Immutable Security &amp; Administrative Audit Logs
            </h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              Tracks logins, document uploads/deletions, role mutations, and configuration updates ({org?.name})
            </p>

            <div className="mt-4 max-h-[460px] overflow-y-auto divide-y divide-slate-100 text-xs">
              {logs.map((log) => (
                <div key={log.id} className="py-2.5 flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[11px] font-bold text-indigo-700">
                        {log.action}
                      </span>
                      <span className="font-semibold text-slate-800">
                        {log.actor_email}
                      </span>
                    </div>
                    {log.details_json && Object.keys(log.details_json).length > 0 && (
                      <p className="mt-1 font-mono text-[11px] text-slate-500">
                        {JSON.stringify(log.details_json)}
                      </p>
                    )}
                  </div>
                  <div className="text-right text-[11px] text-slate-400 shrink-0">
                    <p>{new Date(log.created_at).toLocaleString()}</p>
                    <p>{log.ip_address || "127.0.0.1"}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

