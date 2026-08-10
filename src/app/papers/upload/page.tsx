"use client";
import { useState, useCallback, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "@/services/api";
import { Upload, FileText, CheckCircle, XCircle, Loader2, BookOpen, ArrowRight } from "lucide-react";

export default function UploadPage() {
  const router = useRouter();
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState<any[]>([]);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = useCallback(async (files: FileList | File[]) => {
    setUploading(true);
    const fileArr = Array.from(files).filter(f => f.name.toLowerCase().endsWith(".pdf"));
    const newResults: any[] = [];
    for (const file of fileArr) {
      try {
        const r = await api.uploadPaper(file);
        newResults.push({ name: file.name, success: true, id: r.id, message: r.message });
      } catch (e: any) {
        newResults.push({ name: file.name, success: false, message: e.message });
      }
    }
    setResults((prev) => [...newResults, ...prev]);
    setUploading(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files);
  }, [handleFiles]);

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold mb-2">上传论文</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-6">支持 PDF 格式，单篇或多篇批量上传</p>

      {/* Drop zone */}
      <div onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)} onDrop={handleDrop}
        className={"border-2 border-dashed rounded-xl p-12 text-center transition-colors " + (dragOver ? "border-primary-500 bg-primary-50 dark:bg-primary-900/20" : "border-gray-300 dark:border-gray-700")}>
        <Upload size={48} className={"mx-auto mb-4 " + (dragOver ? "text-primary-500" : "text-gray-300 dark:text-gray-600")} />
        <p className="text-gray-600 dark:text-gray-400 mb-2">拖拽 PDF 文件到此处，或点击选择文件</p>
        <label className="inline-block bg-primary-600 text-white px-5 py-2 rounded-lg cursor-pointer hover:bg-primary-700 transition-colors">
          选择文件
          <input type="file" accept=".pdf" multiple className="hidden" onChange={(e) => e.target.files && handleFiles(e.target.files)} />
        </label>
      </div>

      {/* Upload status */}
      {uploading && (
        <div className="flex items-center gap-2 mt-4 text-primary-600">
          <Loader2 size={18} className="animate-spin" />
          <span>正在上传...</span>
        </div>
      )}

      {/* Results */}
      {results.length > 0 && (
        <div className="mt-6 bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 divide-y divide-gray-100 dark:divide-gray-800">
          <div className="px-4 py-3 font-medium text-sm border-b border-gray-200 dark:border-gray-800">上传结果</div>
          {results.map((r, i) => (
            <div key={i} className="flex items-center gap-3 px-4 py-3">
              {r.success ? <CheckCircle size={18} className="text-green-500 flex-shrink-0" /> : <XCircle size={18} className="text-red-500 flex-shrink-0" />}
              <div className="flex-1 min-w-0">
                <p className="text-sm truncate">{r.name}</p>
                <p className="text-xs text-gray-400">{r.message}</p>
              </div>
              {r.success && (
                <button onClick={() => router.push("/papers/" + r.id)} className="text-xs text-primary-600 hover:underline flex-shrink-0">
                  阅读
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Uploaded papers list */}
      <PapersList />
    </div>
  );



function PapersList() {
  const [papers, setPapers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listPapers({ page_size: 50 }).then((r) => {
      setPapers(r.papers);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="mt-8 text-center text-sm text-gray-400">加载中...</div>;
  }

  if (papers.length === 0) {
    return null;
  }

  return (
    <div className="mt-8">
      <h2 className="text-lg font-bold mb-4">已上传的文献</h2>
      <div className="flex flex-col gap-2">
        {papers.map((p) => (
          <Link key={p.id} href={"/papers/" + p.id}
            className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 px-4 py-3 hover:shadow-md transition-shadow flex items-center gap-4">
            <div className="flex-1 min-w-0">
              <h3 className="font-medium text-sm truncate">{p.title || p.file_name}</h3>
              <p className="text-xs text-gray-400 truncate">
                {p.authors?.length > 0 ? p.authors.slice(0, 2).map((a: any) => a.name).join(", ") : "未知"}
                {p.year ? " (" + p.year + ")" : ""}
              </p>
            </div>
            <span className={"flex-shrink-0 px-2 py-0.5 rounded-full text-xs " + (p.parsed === 2 ? "bg-green-100 text-green-700" : "bg-yellow-100 text-yellow-700")}>
              {p.parsed === 2 ? "已解析" : "待解析"}
            </span>
            <ArrowRight size={14} className="text-gray-300 flex-shrink-0" />
          </Link>
        ))}
      </div>
    </div>
  );
}

}
