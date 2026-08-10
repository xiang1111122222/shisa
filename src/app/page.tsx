"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import { BookOpen, Upload, FileText, Clock, TrendingUp, ArrowRight } from "lucide-react";

export default function Dashboard() {
  const [papers, setPapers] = useState<any[]>([]);
  const [stats, setStats] = useState({ total: 0, reading: 0, completed: 0 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listPapers({ page_size: 8, sort_by: "created_at", sort_order: "desc" }).then((r) => {
      setPapers(r.papers);
      setStats({ total: r.total, reading: 0, completed: 0 });
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">狮萨</h1>
          <p className="text-gray-500 dark:text-gray-400 mt-1">AI 文献阅读与科研助手</p>
        </div>
        <Link href="/papers/upload" className="flex items-center gap-2 bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 transition-colors">
          <Upload size={18} />
          上传论文
        </Link>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="bg-white dark:bg-gray-900 rounded-xl p-5 border border-gray-200 dark:border-gray-800">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-100 dark:bg-blue-900/30 rounded-lg"><BookOpen size={22} className="text-blue-600 dark:text-blue-400" /></div>
            <div><p className="text-2xl font-bold">{stats.total}</p><p className="text-sm text-gray-500">论文总数</p></div>
          </div>
        </div>
        <div className="bg-white dark:bg-gray-900 rounded-xl p-5 border border-gray-200 dark:border-gray-800">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-amber-100 dark:bg-amber-900/30 rounded-lg"><FileText size={22} className="text-amber-600 dark:text-amber-400" /></div>
            <div><p className="text-2xl font-bold">{papers.filter(p => p.parsed === 2).length}</p><p className="text-sm text-gray-500">已解析</p></div>
          </div>
        </div>
        <div className="bg-white dark:bg-gray-900 rounded-xl p-5 border border-gray-200 dark:border-gray-800">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-green-100 dark:bg-green-900/30 rounded-lg"><TrendingUp size={22} className="text-green-600 dark:text-green-400" /></div>
            <div><p className="text-2xl font-bold">{papers.filter(p => p.reading_progress?.is_completed).length}</p><p className="text-sm text-gray-500">已读完</p></div>
          </div>
        </div>
      </div>

      {/* Recent papers */}
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800">
        <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-800">
          <h2 className="font-semibold">最近论文</h2>
          <Link href="/library" className="text-sm text-primary-600 hover:text-primary-700 flex items-center gap-1">查看全部 <ArrowRight size={14} /></Link>
        </div>
        <div className="divide-y divide-gray-100 dark:divide-gray-800">
          {loading ? (
            <div className="p-8 text-center text-gray-400">加载中...</div>
          ) : papers.length === 0 ? (
            <div className="p-8 text-center text-gray-400">
              <Upload size={40} className="mx-auto mb-3 opacity-40" />
              <p>还没有论文</p>
              <Link href="/papers/upload" className="text-primary-600 hover:underline text-sm mt-2 inline-block">上传第一篇论文</Link>
            </div>
          ) : papers.map((p) => (
            <Link key={p.id} href={"/papers/" + p.id} className="flex items-center justify-between px-4 py-3 hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
              <div className="flex-1 min-w-0">
                <p className="font-medium text-sm truncate">{p.title || p.file_name}</p>
                <p className="text-xs text-gray-400 mt-0.5">
                  {p.authors?.length > 0 ? p.authors.map((a: any) => a.name).join(", ") : "未知作者"}
                  {p.year ? " - " + p.year : ""}
                </p>
              </div>
              <div className="flex items-center gap-2 ml-4">
                {p.reading_progress?.current_page ? (
                  <span className="text-xs text-gray-400">第{p.reading_progress.current_page}页</span>
                ) : null}
                <ArrowRight size={16} className="text-gray-300" />
              </div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
