"use client";

import React from "react";

function renderInlineMarkdown(text: string): React.ReactNode[] {
  // Clean citation brackets like 【...】 into subtle badges
  const cleanedText = text.replace(/【([^】]+)】/g, " ($1)");
  const parts = cleanedText.split(/(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={idx} className="italic text-slate-500">
          {part.slice(1, -1)}
        </em>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded-md bg-indigo-50 border border-indigo-100 px-1.5 py-0.5 font-mono text-[12px] font-medium text-indigo-700"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export function MarkdownMessage({ content }: { content: string }) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const elements: React.ReactNode[] = [];
  let listItems: { type: "ul" | "ol"; items: string[] } | null = null;
  let tableRows: string[][] = [];

  const flushList = (keyPrefix: string) => {
    if (!listItems) return;
    if (listItems.type === "ul") {
      elements.push(
        <ul
          key={`${keyPrefix}-ul`}
          className="my-3 space-y-2 text-[13.5px] sm:text-sm text-slate-700 leading-relaxed"
        >
          {listItems.items.map((item, i) => (
            <li key={i} className="flex items-start gap-2.5">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-600" />
              <span className="flex-1">{renderInlineMarkdown(item)}</span>
            </li>
          ))}
        </ul>
      );
    } else {
      elements.push(
        <ol
          key={`${keyPrefix}-ol`}
          className="my-3 space-y-2.5 text-[13.5px] sm:text-sm text-slate-700 leading-relaxed"
        >
          {listItems.items.map((item, i) => (
            <li key={i} className="flex items-start gap-2.5">
              <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-indigo-50 text-[11px] font-bold text-indigo-700 border border-indigo-200/60">
                {i + 1}
              </span>
              <span className="flex-1">{renderInlineMarkdown(item)}</span>
            </li>
          ))}
        </ol>
      );
    }
    listItems = null;
  };

  const flushTable = (keyPrefix: string) => {
    if (tableRows.length === 0) return;
    const header = tableRows[0];
    const body = tableRows
      .slice(1)
      .filter((r) => !r.every((c) => /^[-:\s]+$/.test(c)));
    elements.push(
      <div
        key={`${keyPrefix}-tbl`}
        className="my-3.5 overflow-x-auto rounded-xl border border-slate-200 shadow-sm"
      >
        <table className="w-full text-left text-xs sm:text-[13px]">
          <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-800">
            <tr>
              {header.map((cell, idx) => (
                <th key={idx} className="px-3.5 py-2.5">
                  {renderInlineMarkdown(cell)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {body.map((row, rIdx) => (
              <tr key={rIdx} className="hover:bg-indigo-50/30 transition-colors">
                {row.map((cell, cIdx) => (
                  <td key={cIdx} className="px-3.5 py-2.5 text-slate-700">
                    {renderInlineMarkdown(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
    tableRows = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();

    if (!trimmed) {
      flushList(`line-${idx}`);
      flushTable(`line-${idx}`);
      return;
    }

    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      flushList(`line-${idx}`);
      const cells = trimmed
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      tableRows.push(cells);
      return;
    } else {
      flushTable(`line-${idx}`);
    }

    if (/^---+$/.test(trimmed)) {
      flushList(`line-${idx}`);
      elements.push(<hr key={`hr-${idx}`} className="my-3.5 border-slate-100" />);
      return;
    }

    if (trimmed.startsWith("### ")) {
      flushList(`line-${idx}`);
      elements.push(
        <h4
          key={`h3-${idx}`}
          className="mt-4 mb-1.5 text-sm font-bold text-slate-900"
        >
          {renderInlineMarkdown(trimmed.slice(4))}
        </h4>
      );
      return;
    }
    if (trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      flushList(`line-${idx}`);
      const hText = trimmed.replace(/^#+\s+/, "");
      elements.push(
        <h3
          key={`h2-${idx}`}
          className="mt-4 mb-1.5 text-sm sm:text-base font-bold text-slate-900"
        >
          {renderInlineMarkdown(hText)}
        </h3>
      );
      return;
    }

    const ulMatch = trimmed.match(/^[-•*]\s+(.+)$/);
    if (ulMatch) {
      if (listItems && listItems.type !== "ul") {
        flushList(`line-${idx}`);
      }
      if (!listItems) {
        listItems = { type: "ul", items: [] };
      }
      listItems.items.push(ulMatch[1]);
      return;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      if (listItems && listItems.type !== "ol") {
        flushList(`line-${idx}`);
      }
      if (!listItems) {
        listItems = { type: "ol", items: [] };
      }
      listItems.items.push(olMatch[1]);
      return;
    }

    flushList(`line-${idx}`);
    elements.push(
      <p
        key={`p-${idx}`}
        className="my-2 text-[13.5px] sm:text-sm leading-relaxed text-slate-700"
      >
        {renderInlineMarkdown(trimmed)}
      </p>
    );
  });

  flushList("final");
  flushTable("final");

  return <div className="space-y-1">{elements}</div>;
}
