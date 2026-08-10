"use client";
import { useState, useEffect, useRef } from "react";

interface PageViewerProps {
  text: string;
  paper: any;
  pdfUrl: string;
}

interface PageSection {
  title: string;
  body: string;
  isImportant: boolean;
}

export default function PageViewer({ text, paper, pdfUrl }: PageViewerProps) {
  const totalPages = paper?.page_count || 30;
  const [currentPage, setCurrentPage] = useState(1);
  const [pageData, setPageData] = useState<Record<number, string>>({});
  const [loadingPage, setLoadingPage] = useState<number | null>(null);
  const [preloadedPages, setPreloadedPages] = useState<Set<number>>(new Set());
  const iframeRef = useRef<HTMLIFrameElement>(null);

  // Load page analysis when page changes, preload adjacent pages
  useEffect(() => {
    if (!pageData[currentPage]) {
      loadPageContent(currentPage);
    }
    // Preload next 2 pages
    for (let p = currentPage + 1; p <= Math.min(totalPages, currentPage + 2); p++) {
      if (!pageData[p] && !preloadedPages.has(p)) {
        preloadPageContent(p);
      }
    }
  }, [currentPage]);

  // Sync PDF iframe page
  useEffect(() => {
    if (iframeRef.current && pdfUrl) {
      const base = pdfUrl.split("#")[0];
      iframeRef.current.src = base + "#page=" + currentPage;
    }
  }, [currentPage, pdfUrl]);

  const loadPageContent = async (page: number) => {
    setLoadingPage(page);
    try {
      const resp = await fetch("/api/chat/page-reading", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paper_id: paper.id, page: page, message: "page reading" }),
      });
      const data = await resp.json();
      if (data && data.content) {
        setPageData((prev) => ({ ...prev, [page]: data.content }));
      }
    } catch {}
    setLoadingPage(null);
  };

  const preloadPageContent = async (page: number) => {
    setPreloadedPages((prev) => new Set(prev).add(page));
    try {
      const resp = await fetch("/api/chat/page-reading", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paper_id: paper.id, page: page, message: "page reading" }),
      });
      const data = await resp.json();
      if (data && data.content) {
        setPageData((prev) => ({ ...prev, [page]: data.content }));
      }
    } catch {}
  };

  const parseSections = (raw: string): PageSection[] => {
    // Split by 【section_name】
    const sectionRegex = /【([^】]+)】/g;
    const result: PageSection[] = [];
    let lastIndex = 0;
    let match;
    const pieces: { title: string; start: number; end: number }[] = [];

    while ((match = sectionRegex.exec(raw)) !== null) {
      if (pieces.length > 0) {
        pieces[pieces.length - 1].end = match.index;
      }
      pieces.push({ title: match[1], start: match.index + match[0].length, end: raw.length });
    }

    if (pieces.length === 0) {
      // No sections found, treat entire content as body
      const cleanText = raw.replace(/null\s*/gi, "").replace(/\uFFFD/g, "").trim();
      if (cleanText) {
        return [{ title: "页面内容", body: cleanText, isImportant: false }];
      }
      return [];
    }

    for (const piece of pieces) {
      const body = raw.slice(piece.start, piece.end).trim();
      if (body) {
        const isImportant = piece.title === "重点内容" || piece.title === "中文翻译";
        result.push({ title: piece.title, body, isImportant });
      }
    }
    return result;
  };

  const raw = pageData[currentPage] || "";
  const sections = raw ? parseSections(raw) : [];

  // Section styling
  const getSectionStyle = (title: string, isImportant: boolean) => {
    const styleMap: Record<string, string> = {
      "中文翻译": "border-l-4 border-blue-500 bg-blue-50 dark:bg-blue-900/20",
      "重点内容": isImportant
        ? "border-l-4 border-yellow-500 bg-yellow-50 dark:bg-yellow-900/20"
        : "border-l-4 border-yellow-400 bg-yellow-50",
      "研究方法": "border-l-4 border-green-500 bg-green-50 dark:bg-green-900/20",
      "主要结论": "border-l-4 border-purple-500 bg-purple-50 dark:bg-purple-900/20",
      "专业术语": "border-l-4 border-teal-500 bg-teal-50 dark:bg-teal-900/20",
      "阅读建议": "border-l-4 border-orange-500 bg-orange-50 dark:bg-orange-900/20",
    };
    return styleMap[title] || "border-l-4 border-gray-300 bg-gray-50 dark:bg-gray-800";
  };

  const getTitleIcon = (title: string): string => {
    const iconMap: Record<string, string> = {
      "中文翻译": "📖",
      "重点内容": "⭐",
      "研究方法": "🔬",
      "主要结论": "📌",
      "专业术语": "📝",
      "阅读建议": "💡",
    };
    return iconMap[title] || "📄";
  };

  const renderBody = (body: string, isImportant: boolean) => {
    return (
      <div className="text-sm leading-relaxed whitespace-pre-wrap">
        {body.split("\n").map((line, i) => {
          const trimmed = line.trim();
          if (!trimmed) return <br key={i} />;
          // Highlight important content with yellow background
          if (isImportant) {
            return (
              <span key={i}>
                <mark className="bg-yellow-200 dark:bg-yellow-700/40 px-0.5 rounded">{trimmed}</mark>
                <br />
              </span>
            );
          }
          return (
            <span key={i}>
              {trimmed}
              <br />
            </span>
          );
        })}
      </div>
    );
  };

  return (
    <div className="flex -mx-4 sm:-mx-6 h-[85vh]">
      {/* Left: Independent scrolling page cards */}
      <div className="w-1/2 overflow-y-auto bg-white dark:bg-gray-900 border-r border-gray-200 dark:border-gray-800 p-5">
        <div className="flex items-center justify-between mb-4 pb-3 border-b border-gray-200 dark:border-gray-700">
          <h3 className="text-sm font-bold text-gray-800 dark:text-gray-200">AI 重点阅读</h3>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setCurrentPage(Math.max(1, currentPage - 1))}
              className="px-2.5 py-1 text-xs bg-gray-100 dark:bg-gray-800 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors text-gray-600 dark:text-gray-300"
            >
              上一页
            </button>
            <span className="text-xs font-semibold text-gray-500 min-w-[70px] text-center">
              【第{currentPage}页】
            </span>
            <button
              onClick={() => setCurrentPage(Math.min(totalPages, currentPage + 1))}
              className="px-2.5 py-1 text-xs bg-gray-100 dark:bg-gray-800 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors text-gray-600 dark:text-gray-300"
            >
              下一页
            </button>
          </div>
        </div>

        {loadingPage === currentPage ? (
          <div className="flex flex-col items-center justify-center py-20 text-gray-400">
            <svg className="animate-spin h-8 w-8 mb-3 text-primary-500" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            <p className="text-sm font-medium">AI 分析第 {currentPage} 页...</p>
          </div>
        ) : sections.length > 0 ? (
          <div className="space-y-4">
            {/* Page Card */}
            <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 shadow-sm">
              {/* Page Card Header */}
              <div className="px-4 py-2 bg-gray-100 dark:bg-gray-700 border-b border-gray-200 dark:border-gray-600 rounded-t-xl flex items-center gap-2">
                <span className="text-xs font-bold text-gray-500 dark:text-gray-300">【第{currentPage}页】阅读卡片</span>
              </div>
              {/* Page Card Body */}
              <div className="p-4 space-y-4">
                {sections.map((s, i) => (
                  <div key={i} className={getSectionStyle(s.title, s.isImportant) + " rounded-lg p-3 transition-all hover:shadow-md"}>
                    <h4 className="text-xs font-bold mb-2 flex items-center gap-1.5 text-gray-700 dark:text-gray-200">
                      <span>{getTitleIcon(s.title)}</span>
                      <span>{s.title}</span>
                    </h4>
                    {renderBody(s.body, s.isImportant)}
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center h-full text-gray-400 text-sm">
            <p className="mb-2 font-medium">点击"下一页"查看分析</p>
            <p className="text-xs text-gray-500">每页显示中文翻译、重点内容、研究方法、主要结论、术语解释和阅读建议</p>
          </div>
        )}

        {/* Page navigation at bottom */}
        <div className="mt-4 flex items-center justify-center gap-2 pt-3 border-t border-gray-200 dark:border-gray-700">
          <button
            onClick={() => setCurrentPage(Math.max(1, currentPage - 1))}
            className="px-3 py-1 text-xs bg-gray-100 dark:bg-gray-800 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors text-gray-600 dark:text-gray-300"
          >
            上一页
          </button>
          <span className="text-xs font-medium text-gray-400">
            {currentPage} / {totalPages}
          </span>
          <button
            onClick={() => setCurrentPage(Math.min(totalPages, currentPage + 1))}
            className="px-3 py-1 text-xs bg-gray-100 dark:bg-gray-800 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors text-gray-600 dark:text-gray-300"
          >
            下一页
          </button>
        </div>
      </div>

      {/* Right: Independent PDF reader */}
      <div className="w-1/2 overflow-y-auto bg-gray-100 dark:bg-gray-800">
        {pdfUrl ? (
          <iframe
            ref={iframeRef}
            src={pdfUrl + "#page=1"}
            className="w-full"
            style={{ border: "none", minHeight: "2000px" }}
            title="PDF"
          />
        ) : (
          <p className="text-gray-400 text-sm p-4">PDF 不可用</p>
        )}
      </div>
    </div>
  );
}
