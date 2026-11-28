"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Users,
  FileText,
  CheckCircle2,
  AlertTriangle,
  MessageSquare,
  HelpCircle,
  ThumbsUp,
  ArrowUpRight,
  Layers,
} from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";

interface OverviewStats {
  organization_id: string;
  organization_name: string;
  total_employees: number;
  total_documents: number;
  indexed_documents: number;
  failed_documents: number;
  total_chunks: number;
  total_conversations: number;
  total_questions: number;
  grounded_answer_rate: number;
  avg_latency_ms: number;
  positive_feedback: number;
  negative_feedback: number;
  satisfaction_rate: number;
}

interface UsageStats {
  daily_chat_usage: { date: string; questions: number }[];
  most_frequently_asked_questions: { question: string; count: number }[];
  user_activity: {
    user_id: string;
    full_name: string;
    email: string;
    questions_asked: number;
  }[];
  feedback_distribution: { positive: number; negative: number };
}

interface DocumentAnalytics {
  documents: {
    document_id: string;
    title: string;
    filename: string;
    category: string;
    status: string;
    chunk_count: number;
    page_count: number;
    times_cited: number;
  }[];
  category_breakdown: { category: string; count: number }[];
  total_storage_bytes: number;
}

export default function AdminDashboardPage() {
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [usage, setUsage] = useState<UsageStats | null>(null);
  const [docAnalytics, setDocAnalytics] = useState<DocumentAnalytics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadAll = async () => {
      try {
        const [ov, us, da] = await Promise.all([
          apiFetch<OverviewStats>("/admin/analytics/overview"),
          apiFetch<UsageStats>("/admin/analytics/usage"),
          apiFetch<DocumentAnalytics>("/admin/analytics/documents"),
        ]);
        setOverview(ov);
        setUsage(us);
        setDocAnalytics(da);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to load admin analytics.");
      }
    };
    loadAll();
  }, []);

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Company Admin Dashboard &amp; Analytics
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Real-time knowledge base health, employee query volume, and RAG citation metrics for{" "}
              <span className="font-semibold text-slate-700">
                {overview?.organization_name || "your workspace"}
              </span>
            </p>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              href="/admin/documents"
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Manage Knowledge Base
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              href="/admin/users"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Manage Employees
            </Link>
          </div>
        </div>

        {error && (
          <div className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
            {error}
          </div>
        )}

        {overview && (
          <>
            {/* Top 6 KPI Cards */}
            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Total Employees</span>
                  <Users className="h-4 w-4 text-indigo-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview.total_employees}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">Active workspace members</p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Total Documents</span>
                  <FileText className="h-4 w-4 text-indigo-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview.total_documents}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {overview.total_chunks} vector chunks
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Indexed Docs</span>
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-emerald-700">
                  {overview.indexed_documents}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">Ready for RAG retrieval</p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Failed Jobs</span>
                  <AlertTriangle className="h-4 w-4 text-amber-500" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview.failed_documents}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">Ingestion errors</p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Conversations</span>
                  <MessageSquare className="h-4 w-4 text-indigo-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview.total_conversations}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {overview.total_questions} employee questions
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Feedback Score</span>
                  <ThumbsUp className="h-4 w-4 text-emerald-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview.satisfaction_rate}%
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {overview.positive_feedback} pos / {overview.negative_feedback} neg
                </p>
              </div>
            </div>

            {/* Middle Analytics Grid */}
            <div className="mt-6 grid gap-6 lg:grid-cols-12">
              {/* Daily Chat Activity & Top Questions */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-7">
                <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <HelpCircle className="h-4 w-4 text-indigo-600" />
                  Most Frequently Asked Employee Questions
                </h2>
                <div className="mt-4 divide-y divide-slate-100">
                  {usage?.most_frequently_asked_questions.length ? (
                    usage.most_frequently_asked_questions.map((item, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between py-2.5 text-xs"
                      >
                        <span className="font-medium text-slate-800 truncate pr-4">
                          {idx + 1}. {item.question}
                        </span>
                        <span className="shrink-0 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700">
                          {item.count}x asked
                        </span>
                      </div>
                    ))
                  ) : (
                    <p className="py-6 text-center text-xs text-slate-400">
                      No questions recorded yet.
                    </p>
                  )}
                </div>

                {/* 7-Day Activity Strip */}
                {usage && (
                  <div className="mt-6 border-t border-slate-100 pt-4">
                    <p className="text-xs font-semibold text-slate-700">
                      7-Day Query Volume (Database Records):
                    </p>
                    <div className="mt-3 grid grid-cols-7 gap-2">
                      {usage.daily_chat_usage.map((d) => (
                        <div
                          key={d.date}
                          className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-center"
                        >
                          <p className="text-sm font-bold text-indigo-700">
                            {d.questions}
                          </p>
                          <p className="mt-0.5 text-[10px] text-slate-400">
                            {d.date.slice(5)}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Document Usage & Citation Leaderboard */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-5">
                <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Layers className="h-4 w-4 text-indigo-600" />
                  Knowledge Base Citation Leaderboard
                </h2>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Most referenced company documents in AI answers
                </p>

                <div className="mt-4 divide-y divide-slate-100">
                  {docAnalytics?.documents.map((d) => (
                    <div
                      key={d.document_id}
                      className="flex items-center justify-between py-2.5 text-xs"
                    >
                      <div className="pr-3 truncate">
                        <p className="font-semibold text-slate-800 truncate">
                          {d.title}
                        </p>
                        <p className="text-[11px] text-slate-400">
                          {d.category} • {d.chunk_count} chunks • {d.page_count} pages
                        </p>
                      </div>
                      <span className="shrink-0 rounded-md bg-emerald-50 px-2.5 py-1 text-[11px] font-bold text-emerald-700 border border-emerald-200">
                        {d.times_cited} citations
                      </span>
                    </div>
                  ))}
                </div>

                {/* User Activity */}
                {usage && usage.user_activity.length > 0 && (
                  <div className="mt-5 border-t border-slate-100 pt-4">
                    <p className="text-xs font-semibold text-slate-700">
                      Most Active Employees:
                    </p>
                    <div className="mt-2 space-y-1.5">
                      {usage.user_activity.map((ua) => (
                        <div
                          key={ua.user_id}
                          className="flex items-center justify-between text-xs text-slate-600"
                        >
                          <span>
                            {ua.full_name}{" "}
                            <span className="text-slate-400">({ua.email})</span>
                          </span>
                          <span className="font-semibold text-slate-800">
                            {ua.questions_asked} queries
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

