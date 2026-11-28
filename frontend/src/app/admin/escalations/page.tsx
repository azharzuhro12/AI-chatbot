"use client";

import React, { useEffect, useState } from "react";
import {
  Headset,
  CheckCircle2,
  Clock,
  Send,
  BookOpen,
  AlertCircle,
} from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";
import { EscalationTicketItem } from "@/types/api";

export default function AdminEscalationsPage() {
  const [tickets, setTickets] = useState<EscalationTicketItem[]>([]);
  const [filter, setFilter] = useState<"ALL" | "pending" | "answered">("ALL");
  const [replyTextMap, setReplyTextMap] = useState<Record<string, string>>({});
  const [addToKbMap, setAddToKbMap] = useState<Record<string, boolean>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadTickets = async () => {
    try {
      const qs = filter !== "ALL" ? `?status=${filter}` : "";
      const list = await apiFetch<EscalationTicketItem[]>(`/escalations${qs}`);
      setTickets(list);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Gagal memuat antrean eskalasi.");
    }
  };

  useEffect(() => {
    loadTickets();
  }, [filter]);

  const handleResolve = async (ticketId: string) => {
    const answerText = (replyTextMap[ticketId] || "").trim();
    if (!answerText) return;
    setError(null);
    setMessage(null);
    try {
      const addToKb = addToKbMap[ticketId] ?? true;
      await apiFetch(`/escalations/${ticketId}/resolve`, {
        method: "PATCH",
        body: JSON.stringify({
          human_answer: answerText,
          add_to_knowledge_base: addToKb,
          category: "HR & People",
        }),
      });
      setMessage(
        addToKb
          ? "Jawaban resmi PIC telah dikirim ke percakapan karyawan DAN otomatis disimpan ke Knowledge Base agar AI Chatbot bisa menjawab pertanyaan ini ke depannya!"
          : "Jawaban resmi PIC telah dikirim ke percakapan karyawan."
      );
      await loadTickets();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan jawaban PIC.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-6xl px-6 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Antrean Pertanyaan ke Orang / PIC (Human Escalation Queue)
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Daftar pertanyaan karyawan yang belum bisa dijawab oleh Chatbot atau butuh konfirmasi manusia. Jawaban Anda di sini akan otomatis mengajari Chatbot!
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {(["ALL", "pending", "answered"] as const).map((st) => (
              <button
                key={st}
                onClick={() => setFilter(st)}
                className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${
                  filter === st
                    ? "bg-indigo-950 text-white"
                    : "bg-white border border-slate-200 text-slate-600"
                }`}
              >
                {st === "ALL" ? "Semua" : st === "pending" ? "Menunggu Jawaban PIC" : "Sudah Dijawab"}
              </button>
            ))}
          </div>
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

        <div className="mt-6 space-y-4">
          {tickets.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-400">
              <Headset className="mx-auto h-8 w-8 text-slate-300 mb-2" />
              Belum ada pertanyaan yang diteruskan ke PIC manusia.
            </div>
          ) : (
            tickets.map((t) => (
              <div
                key={t.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    {t.status === "pending" ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-bold text-amber-800 border border-amber-200">
                        <Clock className="h-3.5 w-3.5" />
                        Menunggu Jawaban PIC
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-bold text-emerald-700 border border-emerald-200">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Sudah Dijawab oleh {t.answered_by_email}
                      </span>
                    )}
                    <span className="text-xs font-semibold text-slate-800">
                      Penanya: {t.requester_name}
                      {t.requester_contact ? ` (${t.requester_contact})` : ""}
                    </span>
                  </div>

                  <span className="rounded bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                    Tujuan: {t.assigned_department}
                  </span>
                </div>

                <div className="mt-3">
                  <p className="text-xs font-bold text-slate-900">
                    Pertanyaan User: &ldquo;{t.question}&rdquo;
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    Alasan Eskalasi: {t.reason} (Confidence AI: {Math.round(t.confidence_score * 100)}%)
                  </p>
                </div>

                {t.status === "answered" ? (
                  <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50/60 p-3.5 text-xs">
                    <p className="font-bold text-emerald-950">Jawaban Resmi PIC:</p>
                    <p className="mt-1 text-slate-800 whitespace-pre-line">{t.human_answer}</p>
                    {t.added_to_kb && (
                      <p className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-700">
                        <BookOpen className="h-3.5 w-3.5" />
                        Otomatis tersimpan &amp; terindeks di Knowledge Base Chatbot
                      </p>
                    )}
                  </div>
                ) : (
                  <div className="mt-4 space-y-3 border-t border-slate-100 pt-3">
                    <textarea
                      rows={3}
                      value={replyTextMap[t.id] || ""}
                      onChange={(e) =>
                        setReplyTextMap((prev) => ({ ...prev, [t.id]: e.target.value }))
                      }
                      placeholder="Tulis jawaban resmi dari PIC/Admin untuk pertanyaan ini..."
                      className="w-full rounded-lg border border-slate-300 p-3 text-xs focus:border-indigo-600 focus:outline-none"
                    />
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                        <input
                          type="checkbox"
                          checked={addToKbMap[t.id] ?? true}
                          onChange={(e) =>
                            setAddToKbMap((prev) => ({
                              ...prev,
                              [t.id]: e.target.checked,
                            }))
                          }
                          className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                        />
                        Simpan jawaban ini ke Knowledge Base agar ke depannya Chatbot bisa langsung menjawab otomatis
                      </label>

                      <button
                        type="button"
                        onClick={() => handleResolve(t.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        <Send className="h-3.5 w-3.5" />
                        Kirim Jawaban &amp; Ajari Chatbot
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </main>
    </div>
  );
}

