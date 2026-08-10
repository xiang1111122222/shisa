"use client";
import { useEffect, useState } from "react";
import { api } from "@/services/api";
import { BookOpen, Copy, Check, Loader2 } from "lucide-react";

export default function CitationsPage() {
  const [papers, setPapers] = useState<any[]>([]);
  const [citations, setCitations] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(true);
  const [copiedId, setCopiedId] = useState("");
  const [format, setFormat] = useState("gb7714");

  useEffect(() => {
    api.listPapers({ page_size: 100 }).then((r) => {
      setPapers(r.papers);
      setLoading(false);
      // Load citations for all papers
      r.papers.forEach((p: any) => {
        api.getCitation(p.id, "gb7714").then((c) => {
          setCitations((prev) => ({ ...prev, [p.id]: c }));
        }).catch(() => {});
      });
    }).catch(() => setLoading(false));
  }, []);

  const copyCitation = async (text: string, paperId?: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(paperId || "ok");
      setTimeout(() => setCopiedId(""), 2000);
    } catch {}
  };

  const copyAllCitations = async () => {
    const allText = papers.map((p: any) => {
      const cit = citations[p.id];
      return cit ? cit[format] || cit.gb7714 : "";
    }).filter(Boolean).join("\n\n");
    if (!allText) return;
    try {
      await navigator.clipboard.writeText(allText);
      setCopiedId("all");
      setTimeout(() => setCopiedId(""), 2000);
    } catch {}
  };

  if (loading) {
    return <div className="p-6 max-w-6xl mx-auto text-center text-gray-400 py-12">加载中...</div>;
  }

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <h1 className="text-2xl font-bold mb-1">标准引用</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-4">国家标准引用格式（GB/T 7714）· 支持 APA MLA IEEE</p>
      <div className="flex items-center gap-2 mb-6">
        {[
          { key: "gb7714", label: "GB/T 7714" },
          { key: "apa", label: "APA" },
          { key: "mla", label: "MLA" },
          { key: "ieee", label: "IEEE" },
        ].map((fmt) => (
          <button key={fmt.key} onClick={() => setFormat(fmt.key)}
            className={"px-3 py-1.5 rounded-lg text-xs font-medium transition-colors " + (format === fmt.key ? "bg-primary-600 text-white shadow-sm" : "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700")}>
            {fmt.label}
          </button>
        ))}
        <div className="flex-1"></div>
        <button onClick={copyAllCitations}
          className={"px-3 py-1.5 rounded-lg text-xs font-medium transition-colors " + (copiedId === "all" ? "bg-green-600 text-white" : "bg-primary-600 text-white hover:bg-primary-700")}>
          {copiedId === "all" ? "已复制" : "复制全部"}
        </button>
      </div>

      {papers.length === 0 ? (
        <div className="text-center py-12 text-gray-400">
          <BookOpen size={48} className="mx-auto mb-3 opacity-40" />
          <p>还没有上传论文</p>
        </div>
      ) : (
        <div className="space-y-3">
          {papers.map((p) => {
            const cit = citations[p.id];
            return (
              <div key={p.id} className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <h3 className="text-sm font-medium mb-1 truncate">{p.title || p.file_name}</h3>
                    <p className="text-xs text-gray-400 mb-2">
                      {p.authors?.map((a: any) => a.name).join(", ") || "未知作者"}
                      {p.year ? " (" + p.year + ")" : ""}
                    </p>
                    {cit ? (
                      <p className="text-xs text-gray-600 dark:text-gray-400 leading-relaxed bg-gray-50 dark:bg-gray-800 rounded p-2">
                        {cit[format] || cit.gb7714}
                      </p>
                    ) : (
                      <p className="text-xs text-gray-400 italic">生成引用中...</p>
                    )}
                  </div>
                  {cit && (
                    <button onClick={() => copyCitation(cit[format] || cit.gb7714, p.id)}
                      className="flex-shrink-0 p-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors">
                      {copiedId === p.id ? <Check size={16} /> : <Copy size={16} />}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
