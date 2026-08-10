"use client";
import { useEffect, useState } from "react";
import { api } from "@/services/api";
import { Loader2, ChevronDown, X } from "lucide-react";

const colLabels: Record<string, string> = {
  "paper_name": "论文名称",
  "research_topic": "研究主题",
  "theories": "理论基础",
  "methods": "研究方法",
  "variables": "变量",
  "key_findings": "核心发现",
  "limitations": "研究局限"
};
const columns = Object.keys(colLabels).filter(c => c !== "paper_name");

export default function MatrixPage() {
  const [papers, setPapers] = useState<any[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [matrix, setMatrix] = useState<{ columns: string[]; rows: any[] } | null>(null);
  const [loading, setLoading] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);

  useEffect(() => {
    api.listPapers({ page_size: 100 }).then((r) => setPapers(r.papers)).catch(() => {});
  }, []);

  const toggle = (id: string) => {
    setSelected((prev) => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  const generateMatrix = async () => {
    if (selected.length < 2) return;
    setLoading(true);
    try {
      const r = await api.generateMatrix(selected);
      setMatrix(r);
      setDropdownOpen(false);
    } catch (e) { console.error(e); }
    setLoading(false);
  };

  const selectedPapers = papers.filter(p => selected.includes(p.id));

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <h1 className="text-2xl font-bold mb-1">文献矩阵</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-4">选择多篇论文生成对比矩阵</p>

      {/* Compact dropdown selector */}
      <div className="relative mb-6">
        <button onClick={() => setDropdownOpen(!dropdownOpen)}
          className="w-full flex items-center justify-between bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg px-3 py-2 text-sm">
          <span>{selected.length === 0 ? "点击选择论文..." : `已选择 ${selected.length} 篇论文`}</span>
          <ChevronDown size={16} className="text-gray-400" />
        </button>

        {dropdownOpen && (
          <div className="absolute z-10 mt-1 w-full bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg max-h-48 overflow-y-auto">
            {papers.map((p) => {
              const isSel = selected.includes(p.id);
              return (
                <div key={p.id} onClick={(e) => { e.stopPropagation(); toggle(p.id); }}
                  className={"flex items-center gap-2 px-3 py-1.5 text-sm cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800 " + (isSel ? "bg-primary-50 dark:bg-primary-900/20 text-primary-700" : "")}>
                  <input type="checkbox" checked={isSel} readOnly className="accent-primary-600" />
                  <span className="truncate flex-1">{p.title || p.file_name}</span>
                  {p.year && <span className="text-xs text-gray-400 flex-shrink-0">{p.year}</span>}
                </div>
              );
            })}
          </div>
        )}

        {/* Click outside to close dropdown and auto-generate */}
        {dropdownOpen && <div className="fixed inset-0 z-[5]" onClick={() => { setDropdownOpen(false); if (selected.length >= 2) generateMatrix(); }} />}

        {selectedPapers.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            {selectedPapers.map((p) => (
              <span key={p.id} className="inline-flex items-center gap-1 bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300 text-xs px-2 py-0.5 rounded-full">
                {p.title?.slice(0, 20) || p.file_name?.slice(0, 15)}
                <button onClick={(e) => { e.stopPropagation(); toggle(p.id); }} className="hover:text-primary-500"><X size={12} /></button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Matrix table - full width, rich content */}
      {matrix && matrix.rows.length > 0 && (
        <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-800/50">
                <th className="px-4 py-3 text-left font-medium sticky left-0 bg-gray-50 dark:bg-gray-800/50 min-w-[140px]">{colLabels["paper_name"]}</th>
                {columns.map((col) => (
                  <th key={col} className="px-4 py-3 text-left font-medium whitespace-nowrap min-w-[160px]">{colLabels[col]}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
              {matrix.rows.map((row, i) => (
                <tr key={i} className="hover:bg-gray-50 dark:hover:bg-gray-800/30">
                  <td className="px-4 py-3 font-medium sticky left-0 bg-white dark:bg-gray-900">
                    <p className="font-medium text-sm max-w-[180px]" title={row.paper_name}>{row.paper_name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">{row.authors}{row.year ? " (" + row.year + ")" : ""}</p>
                  </td>
                  {columns.map((col) => (
                    <td key={col} className="px-4 py-3 align-top">
                      <p className="text-sm leading-relaxed whitespace-pre-wrap">{row[col] && row[col] !== "-" && row[col] !== "n/a" && row[col] !== "insufficient" ? row[col] : "（暂未分析）"}</p>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {matrix && matrix.rows.length === 0 && (
        <div className="text-center py-12 text-gray-400">
          <p className="text-sm">抱歉，无法生成矩阵。请确保所选论文已完成 AI 分析。</p>
        </div>
      )}

      {/* Matrix conclusion */}
      {matrix && (matrix as any).conclusion && (
        <div className="mt-6 bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-5">
          <h3 className="text-sm font-bold text-gray-500 mb-2">矩阵分析结论</h3>
          <p className="text-sm leading-relaxed text-gray-700 dark:text-gray-300">{(matrix as any).conclusion}</p>
        </div>
      )}
    </div>
  );
}
