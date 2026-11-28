"use client";

import React, { useEffect, useState } from "react";
import { ThumbsUp, ThumbsDown } from "lucide-react";
import { WorkspaceNavbar } from "@/components/WorkspaceNavbar";
import { apiFetch } from "@/lib/api";
import { FeedbackItem } from "@/types/api";

export default function AdminFeedbackPage() {
  const [items, setItems] = useState<FeedbackItem[]>([]);
  const [filter, setFilter] = useState<"ALL" | "positive" | "negative">("ALL");

  useEffect(() => {
    const loadFeedback = async () => {
      try {
        const qs = filter !== "ALL" ? `?rating=${filter}` : "";
        const list = await apiFetch<FeedbackItem[]>(`/admin/feedback${qs}`);
        setItems(list);
      } catch {
        // ignore
      }
    };
    loadFeedback();
  }, [filter]);

  return (
    <div className="min-h-screen bg-slate-50">
      <WorkspaceNavbar />

      <main className="mx-auto max-w-6xl px-6 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Employee Chatbot Feedback Review
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Monitor answer quality ratings and written comments submitted by employees.
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {(["ALL", "positive", "negative"] as const).map((r) => (
              <button
                key={r}
                onClick={() => setFilter(r)}
                className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${
                  filter === r
                    ? "bg-indigo-950 text-white"
                    : "bg-white border border-slate-200 text-slate-600"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-6 space-y-3">
          {items.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-400">
              No feedback entries match the current filter.
            </div>
          ) : (
            items.map((fb) => (
              <div
                key={fb.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                  <div className="flex items-center gap-2">
                    {fb.rating === "positive" ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 border border-emerald-200">
                        <ThumbsUp className="h-3 w-3" />
                        Positive
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700 border border-red-200">
                        <ThumbsDown className="h-3 w-3" />
                        Negative
                      </span>
                    )}
                    <span className="text-xs font-semibold text-slate-800">
                      {fb.user_name} ({fb.user_email})
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-400">
                    {new Date(fb.created_at).toLocaleString()}
                  </span>
                </div>

                {fb.comment && (
                  <p className="mt-3 rounded-lg bg-indigo-50/60 p-3 text-xs font-medium text-indigo-950">
                    &ldquo;{fb.comment}&rdquo;
                  </p>
                )}

                <div className="mt-3 text-xs text-slate-600">
                  <p className="font-semibold text-slate-700">
                    Topic: {fb.question_preview}
                  </p>
                  <p className="mt-1 line-clamp-2 text-slate-500">
                    AI Answer: {fb.answer_preview}
                  </p>
                </div>
              </div>
            ))
          )}
        </div>
      </main>
    </div>
  );
}

