"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Plus,
  Send,
  Search,
  Trash2,
  ThumbsUp,
  ThumbsDown,
  Sparkles,
  RotateCcw,
  Square,
  Edit3,
  Check,
  X,
  UploadCloud,
  ArrowUpRight,
  Copy,
  PanelLeftClose,
  PanelLeftOpen,
  Calendar,
  Receipt,
  UserPlus,
  Shield,
  Bot,
  User,
  MessageSquarePlus,
} from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { MarkdownMessage } from "@/components/MarkdownMessage";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";
import {
  ChatMessage,
  ChatResponsePayload,
  ConversationDetail,
  ConversationSummary,
} from "@/types/api";

const STARTER_CARDS = [
  {
    category: "Cuti & Kehadiran",
    icon: Calendar,
    accent: "text-indigo-600 bg-indigo-50 border-indigo-100",
    title: "Kuota Cuti Tahunan & Carry-Over",
    prompt: "Berapa jumlah cuti tahunan karyawan tetap dan bagaimana aturan carry-over?",
  },
  {
    category: "Finance & Klaim",
    icon: Receipt,
    accent: "text-emerald-600 bg-emerald-50 border-emerald-100",
    title: "Prosedur Klaim Reimbursement",
    prompt: "Apa prosedur pengajuan reimbursement dan kapan dana dicairkan?",
  },
  {
    category: "Karyawan Baru",
    icon: UserPlus,
    accent: "text-amber-600 bg-amber-50 border-amber-100",
    title: "Syarat Dokumen Onboarding",
    prompt: "Dokumen apa saja yang dibutuhkan untuk proses onboarding karyawan baru?",
  },
  {
    category: "IT & Kerja Hybrid",
    icon: Shield,
    accent: "text-sky-600 bg-sky-50 border-sky-100",
    title: "Aturan WFH, Password & VPN",
    prompt: "Bagaimana aturan kerja WFH, standar password, dan penggunaan VPN?",
  },
];

const CATEGORIES = [
  { id: "ALL", label: "Semua Topik" },
  { id: "HR & People", label: "HR & Cuti" },
  { id: "Finance & Reimbursement", label: "Reimbursement" },
  { id: "Onboarding", label: "Onboarding" },
  { id: "IT & Security", label: "IT & Security" },
];

export default function ChatPage() {
  const { user } = useAuth();

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [searchConv, setSearchConv] = useState("");
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedQuestion, setLastFailedQuestion] = useState<string | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);

  // Conversation rename state
  const [editingConvId, setEditingConvId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");

  // Feedback comment modal
  const [feedbackModalMsgId, setFeedbackModalMsgId] = useState<string | null>(null);
  const [feedbackRating, setFeedbackRating] = useState<"positive" | "negative">("positive");
  const [feedbackComment, setFeedbackComment] = useState("");

  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const loadConversations = async (query = "") => {
    try {
      const qs = query ? `?search=${encodeURIComponent(query)}` : "";
      const list = await apiFetch<ConversationSummary[]>(`/conversations${qs}`);
      setConversations(list);
    } catch {
      // ignore initial error
    }
  };

  useEffect(() => {
    loadConversations(searchConv);
  }, [user, user?.active_organization_id, searchConv]);

  const selectConversation = async (convId: string) => {
    setActiveConvId(convId);
    setError(null);
    try {
      const detail = await apiFetch<ConversationDetail>(`/conversations/${convId}`);
      setMessages(detail.messages);
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
      }, 60);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Gagal memuat percakapan.");
    }
  };

  const handleNewConversation = () => {
    setActiveConvId(null);
    setMessages([]);
    setError(null);
    inputRef.current?.focus();
  };

  const handleRenameConversation = async (convId: string) => {
    if (!editingTitle.trim()) return;
    try {
      await apiFetch(`/conversations/${convId}`, {
        method: "PATCH",
        body: JSON.stringify({ title: editingTitle.trim() }),
      });
      setEditingConvId(null);
      await loadConversations(searchConv);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Gagal mengubah judul.");
    }
  };

  const handleDeleteConversation = async (convId: string) => {
    try {
      await apiFetch(`/conversations/${convId}`, { method: "DELETE" });
      if (activeConvId === convId) {
        handleNewConversation();
      }
      await loadConversations(searchConv);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Gagal menghapus percakapan.");
    }
  };

  const handleCopyMessage = (msgId: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedMsgId(msgId);
    setTimeout(() => setCopiedMsgId(null), 1800);
  };

  const handleSendQuestion = async (qText?: string) => {
    const promptText = (qText ?? question).trim();
    if (!promptText || sending) return;

    setError(null);
    setLastFailedQuestion(null);
    setQuestion("");
    setSending(true);

    // Optimistically show user message right away for snappy UX
    const tempUserMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      conversation_id: activeConvId || "temp",
      role: "user",
      content: promptText,
      is_grounded: true,
      confidence_score: 1,
      latency_ms: 0,
      sources: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    setTimeout(() => {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, 40);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const res = await apiFetch<ChatResponsePayload>("/chat", {
        method: "POST",
        signal: controller.signal,
        body: JSON.stringify({
          question: promptText,
          conversation_id: activeConvId,
          category_filter: categoryFilter === "ALL" ? null : categoryFilter,
        }),
      });

      setActiveConvId(res.conversation_id);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempUserMsg.id),
        res.user_message,
        res.assistant_message,
      ]);
      await loadConversations(searchConv);
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
      }, 80);
    } catch (err: unknown) {
      setMessages((prev) => prev.filter((m) => m.id !== tempUserMsg.id));
      if (err instanceof DOMException && err.name === "AbortError") {
        setError("Pembuatan jawaban dihentikan.");
      } else {
        setError(err instanceof Error ? err.message : "Gagal menghubungi server AI.");
        setLastFailedQuestion(promptText);
      }
    } finally {
      setSending(false);
      abortControllerRef.current = null;
    }
  };

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  const openFeedbackModal = (msgId: string, rating: "positive" | "negative") => {
    setFeedbackModalMsgId(msgId);
    setFeedbackRating(rating);
    setFeedbackComment("");
  };

  const submitMessageFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!feedbackModalMsgId) return;
    try {
      await apiFetch("/feedback", {
        method: "POST",
        body: JSON.stringify({
          message_id: feedbackModalMsgId,
          rating: feedbackRating,
          comment: feedbackComment.trim() || null,
        }),
      });
      setMessages((prev) =>
        prev.map((m) =>
          m.id === feedbackModalMsgId ? { ...m, user_feedback: feedbackRating } : m
        )
      );
      setFeedbackModalMsgId(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan feedback.");
    }
  };

  return (
    <div className="flex h-screen flex-col bg-[#F8FAFC]">
      <WorkspaceNavbar />

      <div className="relative mx-auto flex w-full max-w-[1600px] flex-1 overflow-hidden">
        {/* LEFT SIDEBAR: COLLAPSIBLE CONVERSATION HISTORY */}
        <aside
          className={`${
            sidebarOpen ? "w-72" : "w-0 overflow-hidden border-r-0"
          } hidden shrink-0 flex-col border-r border-slate-200/80 bg-white transition-all duration-200 md:flex`}
        >
          <div className="p-3.5 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <button
                onClick={handleNewConversation}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-700 px-3.5 py-2.5 text-xs font-semibold text-white shadow-sm hover:from-indigo-700 hover:to-indigo-800 transition-all"
              >
                <MessageSquarePlus className="h-4 w-4" />
                Chat Baru
              </button>
              <button
                onClick={() => setSidebarOpen(false)}
                title="Sembunyikan Sidebar"
                className="rounded-xl border border-slate-200 p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800 transition-colors"
              >
                <PanelLeftClose className="h-4 w-4" />
              </button>
            </div>

            <div className="relative mt-2.5">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={searchConv}
                onChange={(e) => setSearchConv(e.target.value)}
                placeholder="Cari riwayat percakapan..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50/80 py-1.5 pl-8 pr-3 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none transition-colors"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto px-2.5 py-2 space-y-1">
            <p className="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Riwayat Percakapan
            </p>
            {conversations.length === 0 ? (
              <p className="px-3 py-8 text-center text-xs text-slate-400">
                Belum ada riwayat chat.
              </p>
            ) : (
              conversations.map((conv) => {
                const isSelected = conv.id === activeConvId;
                const isEditing = editingConvId === conv.id;
                return (
                  <div
                    key={conv.id}
                    className={`group relative flex items-center justify-between rounded-xl px-3 py-2.5 text-xs transition-all ${
                      isSelected
                        ? "bg-indigo-50/90 text-indigo-950 font-semibold shadow-sm ring-1 ring-indigo-200/60"
                        : "text-slate-700 hover:bg-slate-100/80"
                    }`}
                  >
                    {isEditing ? (
                      <div className="flex flex-1 items-center gap-1">
                        <input
                          type="text"
                          value={editingTitle}
                          onChange={(e) => setEditingTitle(e.target.value)}
                          className="w-full rounded-md border border-indigo-300 bg-white px-2 py-1 text-xs focus:outline-none"
                        />
                        <button
                          onClick={() => handleRenameConversation(conv.id)}
                          className="rounded p-1 text-emerald-600 hover:bg-emerald-50"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => setEditingConvId(null)}
                          className="rounded p-1 text-slate-400 hover:bg-slate-100"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ) : (
                      <>
                        <button
                          onClick={() => selectConversation(conv.id)}
                          className="flex-1 truncate text-left pr-2"
                        >
                          <p className="truncate leading-snug">{conv.title}</p>
                          <p className="mt-0.5 text-[10px] font-normal text-slate-400">
                            {conv.message_count} pesan
                          </p>
                        </button>
                        <div className="hidden items-center gap-0.5 group-hover:flex">
                          <button
                            onClick={() => {
                              setEditingConvId(conv.id);
                              setEditingTitle(conv.title);
                            }}
                            title="Ubah Judul"
                            className="rounded-md p-1 text-slate-400 hover:bg-white hover:text-slate-700"
                          >
                            <Edit3 className="h-3 w-3" />
                          </button>
                          <button
                            onClick={() => handleDeleteConversation(conv.id)}
                            title="Hapus"
                            className="rounded-md p-1 text-slate-400 hover:bg-white hover:text-red-600"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                );
              })
            )}
          </div>

          <div className="border-t border-slate-100 p-3 bg-slate-50/50">
            <Link
              href={user ? "/admin/documents" : "/login"}
              className="flex items-center justify-between rounded-xl border border-slate-200/90 bg-white px-3.5 py-2.5 text-xs font-semibold text-slate-700 shadow-sm hover:border-indigo-300 hover:text-indigo-700 transition-all"
            >
              <span className="flex items-center gap-2">
                <UploadCloud className="h-4 w-4 text-indigo-600" />
                <span>{user ? "Upload Dokumen Sumber" : "Login Admin (Upload Sumber)"}</span>
              </span>
              <ArrowUpRight className="h-3.5 w-3.5 text-slate-400" />
            </Link>
          </div>
        </aside>

        {/* CENTER: MAIN CONVERSATION AREA */}
        <main className="relative flex flex-1 flex-col overflow-hidden">
          {/* Top Floating Controls Bar */}
          <div className="flex items-center justify-between border-b border-slate-200/70 bg-white/80 px-4 py-2 backdrop-blur-sm">
            <div className="flex items-center gap-2 overflow-x-auto">
              {!sidebarOpen && (
                <button
                  onClick={() => setSidebarOpen(true)}
                  title="Buka Sidebar"
                  className="mr-1 hidden rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-100 md:inline-flex"
                >
                  <PanelLeftOpen className="h-4 w-4" />
                </button>
              )}
              <button
                onClick={handleNewConversation}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 md:hidden"
              >
                <Plus className="h-3.5 w-3.5" />
                Chat Baru
              </button>

              <div className="flex items-center gap-1.5">
                {CATEGORIES.map((cat) => (
                  <button
                    key={cat.id}
                    onClick={() => setCategoryFilter(cat.id)}
                    className={`shrink-0 rounded-full px-3 py-1 text-[11px] font-semibold transition-all ${
                      categoryFilter === cat.id
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200/70"
                    }`}
                  >
                    {cat.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Messages Scroll Area */}
          <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
            <div className="mx-auto max-w-3xl space-y-6 pb-6">
              {messages.length === 0 ? (
                /* ENGAGING HERO EMPTY STATE */
                <div className="pt-4 sm:pt-8 animate-message-in">
                  <div className="text-center">
                    <div className="mx-auto inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-md shadow-indigo-500/15">
                      <Sparkles className="h-7 w-7 text-indigo-100" />
                    </div>
                    <h1 className="mt-4 text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
                      Halo! Ada yang bisa saya bantu hari ini?
                    </h1>
                    <p className="mx-auto mt-2 max-w-xl text-xs sm:text-sm text-slate-500 leading-relaxed">
                      Tanyakan apa saja seputar kebijakan perusahaan, prosedur cuti, klaim reimbursement, onboarding, maupun panduan kerja di{" "}
                      <span className="font-semibold text-slate-700">
                        PT Nusantara Tech Corp
                      </span>
                      .
                    </p>
                  </div>

                  {/* Interactive 2x2 Quick Starter Cards */}
                  <div className="mt-8 grid gap-3 sm:grid-cols-2">
                    {STARTER_CARDS.map((card) => {
                      const Icon = card.icon;
                      return (
                        <button
                          key={card.title}
                          onClick={() => handleSendQuestion(card.prompt)}
                          className="group flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-4 text-left shadow-sm hover:border-indigo-300 hover:shadow-md transition-all"
                        >
                          <div>
                            <div className="flex items-center justify-between">
                              <span
                                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold ${card.accent}`}
                              >
                                <Icon className="h-3.5 w-3.5" />
                                {card.category}
                              </span>
                              <ArrowUpRight className="h-4 w-4 text-slate-300 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-indigo-600" />
                            </div>
                            <h3 className="mt-3 text-sm font-bold text-slate-900 group-hover:text-indigo-700 transition-colors">
                              {card.title}
                            </h3>
                            <p className="mt-1 line-clamp-2 text-xs text-slate-500 leading-relaxed">
                              &ldquo;{card.prompt}&rdquo;
                            </p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : (
                /* CONVERSATION THREAD */
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`animate-message-in flex gap-3 ${
                      msg.role === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    {msg.role === "assistant" && (
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-sm">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    {msg.role === "user" ? (
                      <div className="flex items-start gap-2.5 max-w-[82%]">
                        <div className="rounded-2xl rounded-tr-sm bg-gradient-to-br from-indigo-600 to-indigo-800 px-4 py-3 text-xs sm:text-sm text-white shadow-sm leading-relaxed">
                          {msg.content}
                        </div>
                        <div className="mt-0.5 hidden h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700 sm:flex">
                          <User className="h-4 w-4" />
                        </div>
                      </div>
                    ) : (
                      <div className="flex-1 rounded-2xl border border-slate-200/90 bg-white px-5 py-4 shadow-sm">
                        {/* Formatted Answer Content */}
                        <MarkdownMessage content={msg.content} />

                        {/* Sleek Action Footer */}
                        <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-[11px] text-slate-400">
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => handleCopyMessage(msg.id, msg.content)}
                              className="inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800 transition-colors"
                            >
                              {copiedMsgId === msg.id ? (
                                <>
                                  <Check className="h-3.5 w-3.5 text-emerald-600" />
                                  <span className="text-emerald-700 font-semibold">Tersalin</span>
                                </>
                              ) : (
                                <>
                                  <Copy className="h-3.5 w-3.5" />
                                  <span>Salin</span>
                                </>
                              )}
                            </button>
                          </div>

                          <div className="flex items-center gap-1">
                            <button
                              onClick={() => openFeedbackModal(msg.id, "positive")}
                              title="Jawaban membantu"
                              className={`inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium transition-colors ${
                                msg.user_feedback === "positive"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                              }`}
                            >
                              <ThumbsUp className="h-3.5 w-3.5" />
                            </button>
                            <button
                              onClick={() => openFeedbackModal(msg.id, "negative")}
                              title="Jawaban kurang tepat"
                              className={`inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium transition-colors ${
                                msg.user_feedback === "negative"
                                  ? "bg-red-50 text-red-700"
                                  : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                              }`}
                            >
                              <ThumbsDown className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                ))
              )}

              {sending && (
                <div className="animate-message-in flex items-start gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-sm">
                    <Bot className="h-4 w-4 animate-pulse" />
                  </div>
                  <div className="flex flex-1 items-center justify-between rounded-2xl border border-indigo-100 bg-white px-5 py-4 text-xs text-slate-600 shadow-sm">
                    <div className="flex items-center gap-2.5">
                      <span className="flex gap-1">
                        <span className="h-2 w-2 animate-bounce rounded-full bg-indigo-600 [animation-delay:-0.2s]" />
                        <span className="h-2 w-2 animate-bounce rounded-full bg-indigo-500 [animation-delay:-0.1s]" />
                        <span className="h-2 w-2 animate-bounce rounded-full bg-indigo-400" />
                      </span>
                      <span className="font-medium text-slate-600">
                        Sedang mengetik jawaban...
                      </span>
                    </div>
                    <button
                      onClick={handleStopGeneration}
                      className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
                    >
                      <Square className="h-3 w-3" />
                      Stop
                    </button>
                  </div>
                </div>
              )}

              {error && (
                <div className="flex items-center justify-between rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
                  <span>{error}</span>
                  {lastFailedQuestion && (
                    <button
                      onClick={() => handleSendQuestion(lastFailedQuestion)}
                      className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 font-semibold text-red-700 border border-red-200 hover:bg-red-100"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Coba Lagi
                    </button>
                  )}
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          </div>

          {/* FLOATING MODERN COMPOSER DOCK */}
          <div className="bg-gradient-to-t from-[#F8FAFC] via-[#F8FAFC] to-transparent px-4 pb-4 pt-2 sm:px-8">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendQuestion();
              }}
              className="mx-auto max-w-3xl"
            >
              <div className="flex items-center gap-2 rounded-2xl border border-slate-200/90 bg-white p-2 shadow-lg shadow-slate-900/5 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/15 transition-all">
                <input
                  ref={inputRef}
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  disabled={sending}
                  placeholder="Tanyakan kebijakan perusahaan, cuti, reimbursement, atau SOP..."
                  className="flex-1 bg-transparent px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={sending || !question.trim()}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs sm:text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-40 transition-all"
                >
                  <span>Kirim</span>
                  <Send className="h-3.5 w-3.5" />
                </button>
              </div>
              <p className="mt-1.5 text-center text-[11px] text-slate-400">
                Dijawab otomatis berdasarkan dokumen resmi perusahaan • Jika tidak ditemukan di sumber, silakan hubungi Admin.
              </p>
            </form>
          </div>
        </main>
      </div>

      {/* Feedback Comment Modal */}
      {feedbackModalMsgId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h3 className="text-base font-bold text-slate-900">
              Berikan Masukan ({feedbackRating === "positive" ? "Membantu" : "Kurang Tepat"})
            </h3>
            <form onSubmit={submitMessageFeedback} className="mt-4 space-y-3">
              <textarea
                rows={3}
                value={feedbackComment}
                onChange={(e) => setFeedbackComment(e.target.value)}
                placeholder="Opsional: Tambahkan catatan..."
                className="w-full rounded-xl border border-slate-300 p-3 text-xs focus:border-indigo-600 focus:outline-none"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setFeedbackModalMsgId(null)}
                  className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-600"
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Kirim Masukan
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
