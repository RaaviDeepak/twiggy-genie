import React from "react";
import { CheckCircle2, Loader2, AlertCircle, Terminal } from "lucide-react";
import type { ToolCallLog } from "../types";

export const ToolExecutionCard: React.FC<{ tool: ToolCallLog }> = ({ tool }) => {
  const isRunning = tool.status === "Running";
  const isFailed = tool.status === "Failed";

  return (
    <div className="rounded-2xl border border-plum-100 bg-plum-50/60 px-3.5 py-2.5 text-xs">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-semibold text-plum-900">
          <Terminal className="h-3.5 w-3.5 text-plum-600" />
          <span>MCP Tool: {tool.tool}</span>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold ${
            isRunning
              ? "bg-amber-100 text-amber-800"
              : isFailed
              ? "bg-red-100 text-red-700"
              : "bg-emerald-100 text-emerald-700"
          }`}
        >
          {isRunning ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : isFailed ? (
            <AlertCircle className="h-3 w-3" />
          ) : (
            <CheckCircle2 className="h-3 w-3" />
          )}
          {tool.status}
        </span>
      </div>
      {Object.keys(tool.arguments || {}).length > 0 && (
        <div className="mt-1.5 truncate font-mono text-[11px] text-slate-600">
          args: {JSON.stringify(tool.arguments)}
        </div>
      )}
      {tool.summary && <div className="mt-1 text-slate-700">{tool.summary}</div>}
      {tool.error && <div className="mt-1 font-medium text-red-600">{tool.error}</div>}
    </div>
  );
};
