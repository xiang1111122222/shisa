"use client";
import { useEffect, useState } from "react";
import { api } from "@/services/api";
import { Beaker, Loader2, MessageSquare, GitCompare, AlertTriangle, Send } from "lucide-react";

export default function ResearchPage() {
  const [papers, setPapers] = useState<any[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [response, setResponse] = useState("");
  const [crossResult, setCrossResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<"chat" | "cross" | "conflict">("chat");

  useEffect(() => {
    api.listPapers({ page_size: 100 }).then((r) => setPapers(r.papers)).catch(() => {});
  }, []);

  const toggleSelect = (id: string) => {
    setSelected((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]);
  };

  const handleSubmit = async () => {
    if (selected.length === 0 && !query) return;
    setLoading(true);
    setResponse("");
    setCrossResult(null);
    try {
      if (mode === "chat") {
        const r = await api.researchAssist({ paper_ids: selected.length > 0 ? selected : undefined, query });
        setResponse(r.content);
      } else if (mode === "cross") {
        const r = await api.crossAnalysis(selected);
        setCrossResult(r);
      } else {
        const r = await api.conflictAnalysis(selected);
        setCrossResult(r);
      }
    } catch (e: any) {
      setResponse("Error: " + e.message);
    }
    setLoading(false);
  };

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <h1 className="text-2xl font-bold mb-1">科研助手</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-6">跨论文分析与科研辅助</p>

      <div className="flex gap-2 mb-4">
        {[
          { key: "chat", label: "AI 问答", icon: MessageSquare },
          { key: "cross", label: "文献关联分析", icon: GitCompare },
          { key: "conflict", label: "观点冲突分析", icon: AlertTriangle },
        ].map((m) => (
          <button key={m.key} onClick={() => setMode(m.key as any)}
            className={"flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs " + (mode === m.key ? "bg-primary-600 text-white" : "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400")}>
            <m.icon size={14} /> {m.label}
          </button>
        ))}
      </div>

      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4 mb-4">
        <p className="text-sm font-medium mb-2">选择论文 ({selected.length})</p>
        <div className="flex flex-wrap gap-2">
          {papers.map((p) => (
            <button key={p.id} onClick={() => toggleSelect(p.id)}
              className={"px-2 py-1 rounded text-xs border " + (selected.includes(p.id) ? "bg-primary-100 dark:bg-primary-900/30 border-primary-300 text-primary-700" : "border-gray-200 dark:border-gray-700 text-gray-500 hover:bg-gray-50 dark:hover:bg-gray-800")}>
              {p.title?.slice(0, 30) || p.file_name}
            </button>
          ))}
        </div>
      </div>

      <div className="flex gap-2 mb-6">
        <input type="text" value={query} onChange={e => setQuery(e.target.value)}
          onKeyDown={e => e.key === "Enter" && handleSubmit()}
          placeholder={mode === "chat" ? "输入科研问题..." : "可选：输入分析方向..."}
          className="flex-1 px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-900 text-sm" />
        <button onClick={handleSubmit} disabled={loading}
          className="px-4 py-2 bg-primary-600 text-white rounded-lg text-sm hover:bg-primary-700 disabled:opacity-50">
          {loading ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
        </button>
      </div>

      {response && (
        <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4">
          <h3 className="font-medium text-sm mb-2">回答</h3>
          <p className="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap leading-relaxed">{response}</p>
        </div>
      )}

      {crossResult && (
        <div className="space-y-4">
          {crossResult.connections?.length > 0 && (
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4">
              <h3 className="font-medium text-sm mb-3">文献关联</h3>
              <div className="space-y-2">
                {crossResult.connections.map((c: any, i: number) => (
                  <div key={i} className="p-3 bg-gray-50 dark:bg-gray-800/50 rounded-lg text-sm">
                    <p className="text-xs text-gray-500 mb-1">{c.type}</p>
                    <p className="text-gray-700 dark:text-gray-300">{c.description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
          {crossResult.conflicts?.length > 0 && (
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-amber-200 dark:border-amber-900/30 p-4">
              <h3 className="font-medium text-sm mb-3 flex items-center gap-1"><AlertTriangle size={14} className="text-amber-500" /> 观点差异</h3>
              <div className="space-y-2">
                {crossResult.conflicts.map((c: any, i: number) => (
                  <div key={i} className="p-3 bg-amber-50 dark:bg-amber-900/10 rounded-lg text-sm">
                    <p className="font-medium text-xs">{c.topic}</p>
                    <p className="text-gray-700 dark:text-gray-300 text-xs mt-1">{c.difference}</p>
                    {c.possible_reasons?.length > 0 && (
                      <p className="text-xs text-gray-400 mt-1">可能原因: {c.possible_reasons.join("; ")}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
          {crossResult.summary && (
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4">
              <p className="text-sm text-gray-700 dark:text-gray-300">{crossResult.summary}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
