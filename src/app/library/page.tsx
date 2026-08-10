"use client";
import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import { Search, BookOpen, Grid3X3, List, ArrowRight } from "lucide-react";

export default function LibraryPage() {
  const [papers, setPapers] = useState<any[]>([]);
  const [tags, setTags] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [searchQ, setSearchQ] = useState("");
  const [selectedTag, setSelectedTag] = useState("");
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [loading, setLoading] = useState(true);

  const loadPapers = useCallback(async () => {
    setLoading(true);
    try {
      const r = await api.listPapers({ page, page_size: 20, search: searchQ || undefined, tag_id: selectedTag || undefined });
      setPapers(r.papers);
      setTotal(r.total);
    } catch (e) { console.error(e); }
    setLoading(false);
  }, [page, searchQ, selectedTag]);

  useEffect(() => { loadPapers(); }, [loadPapers]);
  useEffect(() => { api.listTags().then(setTags).catch(() => {}); }, []);

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">论文库</h1>
      <div className="flex flex-wrap gap-3 mb-6">
        <div className="flex-1 min-w-[200px] relative">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input type="text" value={searchQ} onChange={e => { setSearchQ(e.target.value); setPage(1); }}
            placeholder="搜索论文..." className="w-full pl-9 pr-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-900 text-sm" />
        </div>
      </div>
      {tags.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-4">
          <button onClick={() => setSelectedTag("")}
            className={"px-3 py-1 rounded-full text-xs " + (!selectedTag ? "bg-primary-600 text-white" : "bg-gray-100 dark:bg-gray-800 text-gray-600")}>全部</button>
          {tags.map((t: any) => (
            <button key={t.id} onClick={() => setSelectedTag(t.id)}
              className={"px-3 py-1 rounded-full text-xs " + (selectedTag === t.id ? "bg-primary-600 text-white" : "bg-gray-100 dark:bg-gray-800 text-gray-600")}>
              {t.name}
            </button>
          ))}
        </div>
      )}
      {loading ? (
        <div className="text-center py-12 text-gray-400">加载中...</div>
      ) : papers.length === 0 ? (
        <div className="text-center py-12 text-gray-400">
          <BookOpen size={48} className="mx-auto mb-3 opacity-40" />
          <p>没有找到论文</p>
          <Link href="/papers/upload" className="text-primary-600 hover:underline text-sm mt-2 inline-block">上传论文</Link>
        </div>
      ) : viewMode === "grid" ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {papers.map((p) => (
            <Link key={p.id} href={"/papers/" + p.id}
              className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4 hover:shadow-md transition-shadow">
              <h3 className="font-medium text-sm line-clamp-2 mb-2">{p.title || p.file_name}</h3>
              <p className="text-xs text-gray-400 mb-3">
                {p.authors?.length > 0 ? p.authors.slice(0, 2).map((a: any) => a.name).join(", ") : "未知"}
                {p.authors?.length > 2 ? " 等" : ""}
                {p.year ? " (" + p.year + ")" : ""}
              </p>
              <div className="flex items-center gap-2 text-xs">
                <span className={"px-2 py-0.5 rounded-full " + (p.parsed === 2 ? "bg-green-100 text-green-700" : "bg-yellow-100 text-yellow-700")}>
                  {p.parsed === 2 ? "已解析" : p.parsed === -1 ? "解析失败" : "待解析"}
                </span>
                {p.page_count > 0 && <span className="text-gray-400">{p.page_count}页</span>}
              </div>
            </Link>
          ))}
        </div>
      ) : (
        <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 divide-y divide-gray-100 dark:divide-gray-800">
          {papers.map((p) => (
            <Link key={p.id} href={"/papers/" + p.id} className="flex items-center justify-between px-4 py-3 hover:bg-gray-50 dark:hover:bg-gray-800/50">
              <div className="flex-1 min-w-0">
                <p className="font-medium text-sm truncate">{p.title || p.file_name}</p>
                <p className="text-xs text-gray-400">{p.authors?.map((a: any) => a.name).slice(0, 3).join(", ")}{p.year ? " (" + p.year + ")" : ""}</p>
              </div>
              <ArrowRight size={16} className="text-gray-300 flex-shrink-0" />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
