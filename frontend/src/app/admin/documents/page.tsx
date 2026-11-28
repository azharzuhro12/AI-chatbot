"use client";

import React, { useEffect, useState } from "react";
import {
  UploadCloud,
  Search,
  RefreshCw,
  Trash2,
  Eye,
  CheckCircle2,
  AlertCircle,
  FileText,
  X,
  Power,
} from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";
import { DocumentDetail, DocumentItem } from "@/types/api";

const CATEGORIES = [
  "HR & People",
  "Finance & Reimbursement",
  "Onboarding",
  "IT & Security",
  "SOP & Operations",
  "General",
];

export default function KnowledgeBaseAdminPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [uploadCategory, setUploadCategory] = useState("HR & People");
  const [selectedFiles, setSelectedFiles] = useState<FileList | null>(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [detailDoc, setDetailDoc] = useState<DocumentDetail | null>(null);

  const loadDocuments = async () => {
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (categoryFilter !== "ALL") params.set("category", categoryFilter);
      const list = await apiFetch<DocumentItem[]>(`/documents?${params.toString()}`);
      setDocuments(list);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load documents.");
    }
  };

  useEffect(() => {
    loadDocuments();
  }, [search, categoryFilter]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFiles || selectedFiles.length === 0) return;

    setUploading(true);
    setError(null);
    setMessage(null);

    try {
      const formData = new FormData();
      Array.from(selectedFiles).forEach((file) => {
        formData.append("files", file);
      });
      formData.append("category", uploadCategory);

      const res = await apiFetch<DocumentItem[]>("/documents/upload", {
        method: "POST",
        body: formData,
      });
      setMessage(
        `Successfully uploaded and indexed ${res.length} document(s) into pgvector knowledge base.`
      );
      setSelectedFiles(null);
      await loadDocuments();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleReprocess = async (docId: string) => {
    setError(null);
    try {
      await apiFetch(`/documents/${docId}/reprocess`, { method: "POST" });
      setMessage("Document re-chunked and re-indexed successfully.");
      await loadDocuments();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Reprocess failed.");
    }
  };

  const handleToggleStatus = async (doc: DocumentItem) => {
    const nextStatus = doc.status === "Disabled" ? "Indexed" : "Disabled";
    try {
      await apiFetch(`/documents/${doc.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      await loadDocuments();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Status update failed.");
    }
  };

  const handleDelete = async (docId: string, title: string) => {
    try {
      await apiFetch(`/documents/${docId}`, { method: "DELETE" });
      setMessage(`Deleted '${title}' and purged its vector embeddings.`);
      if (detailDoc?.id === docId) setDetailDoc(null);
      await loadDocuments();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  const inspectDocument = async (docId: string) => {
    try {
      const det = await apiFetch<DocumentDetail>(`/documents/${docId}`);
      setDetailDoc(det);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not load document details.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-7xl px-6 py-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Knowledge Base &amp; Document Management
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Upload company SOPs, HR handbooks, and policies (PDF, DOCX, TXT, Markdown). Documents are automatically parsed, chunked, and embedded for RAG retrieval.
          </p>
        </div>

        {message && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{message}</span>
          </div>
        )}
        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Upload Box */}
        <form
          onSubmit={handleUpload}
          className="mt-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="grid items-end gap-4 sm:grid-cols-12">
            <div className="sm:col-span-6">
              <label className="block text-xs font-semibold text-slate-700">
                Select Documents (PDF, DOCX, TXT, MD — Multi-file supported)
              </label>
              <input
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.md"
                onChange={(e) => setSelectedFiles(e.target.files)}
                className="mt-1.5 block w-full rounded-lg border border-dashed border-slate-300 bg-slate-50 p-2 text-xs text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:border-indigo-400"
              />
            </div>

            <div className="sm:col-span-3">
              <label className="block text-xs font-semibold text-slate-700">
                Document Category
              </label>
              <select
                value={uploadCategory}
                onChange={(e) => setUploadCategory(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 focus:border-indigo-600 focus:outline-none"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div className="sm:col-span-3">
              <button
                type="submit"
                disabled={uploading || !selectedFiles || selectedFiles.length === 0}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
              >
                <UploadCloud className="h-4 w-4" />
                {uploading ? "Indexing Vectors..." : "Upload & Index"}
              </button>
            </div>
          </div>
        </form>

        {/* Filter & Document Table */}
        <div className="mt-6 rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search title or filename..."
                className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {["ALL", ...CATEGORIES].map((cat) => (
                <button
                  key={cat}
                  onClick={() => setCategoryFilter(cat)}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-medium ${
                    categoryFilter === cat
                      ? "bg-indigo-950 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Document Title &amp; File</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Pages / Chunks</th>
                  <th className="px-4 py-3">Version</th>
                  <th className="px-4 py-3">Uploader</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {documents.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <FileText className="h-4 w-4 text-indigo-600 shrink-0" />
                        <div>
                          <p className="font-semibold text-slate-900">{doc.title}</p>
                          <p className="text-[11px] text-slate-400">
                            {doc.filename} ({(doc.file_size / 1024).toFixed(1)} KB)
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                        {doc.category}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          doc.status === "Indexed"
                            ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                            : doc.status === "Failed"
                            ? "bg-red-50 text-red-700 border border-red-200"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {doc.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {doc.page_count} p / {doc.chunk_count} chunks
                    </td>
                    <td className="px-4 py-3">v{doc.current_version}</td>
                    <td className="px-4 py-3 text-slate-500">
                      {doc.uploader_name || "Admin"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => inspectDocument(doc.id)}
                          title="Inspect Chunks & Versions"
                          className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-indigo-50 hover:text-indigo-700"
                        >
                          <Eye className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleReprocess(doc.id)}
                          title="Reprocess & Re-embed"
                          className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-indigo-50 hover:text-indigo-700"
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleToggleStatus(doc)}
                          title={doc.status === "Disabled" ? "Enable Document" : "Disable Document"}
                          className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-amber-50 hover:text-amber-700"
                        >
                          <Power className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleDelete(doc.id, doc.title)}
                          title="Delete Document"
                          className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-red-50 hover:text-red-700"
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
        </div>

        {/* Document Detail & Chunk Inspector Modal */}
        {detailDoc && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
            <div className="flex max-h-[85vh] w-full max-w-4xl flex-col rounded-2xl bg-white shadow-xl">
              <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    {detailDoc.title}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {detailDoc.filename} • Version {detailDoc.current_version} •{" "}
                    {detailDoc.chunks.length} Indexed Vector Chunks
                  </p>
                </div>
                <button
                  onClick={() => setDetailDoc(null)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                {detailDoc.chunks.map((ch) => (
                  <div
                    key={ch.id}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs"
                  >
                    <div className="flex items-center justify-between border-b border-slate-200/80 pb-2 text-[11px] font-semibold text-indigo-800">
                      <span>Chunk #{ch.chunk_index + 1}</span>
                      <span>
                        Page {ch.page_number || 1} • {ch.token_count} words
                      </span>
                    </div>
                    <p className="mt-2 whitespace-pre-line font-mono text-slate-700 leading-relaxed">
                      {ch.content}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

