"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { useParams } from "next/navigation";
import { api } from "@/services/api";
import { ArrowLeft, RefreshCw, MessageSquare, X, Send, Loader2 } from "lucide-react";
import PageViewer from "@/components/reader/PageViewer";

export default function PaperPage() {
  const { id } = useParams<{ id: string }>();
  const paperId = id;
  const [paper, setPaper] = useState<any>(null);
  const [pdfUrl, setPdfUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [analysis, setAnalysis] = useState<any[]>([]);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState("");
  const [chatOpen, setChatOpen] = useState(false);
  const [chatMsgs, setChatMsgs] = useState<any[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [analysisProgress, setAnalysisProgress] = useState("");
  const [loadTrigger, setLoadTrigger] = useState(0);
  const [readingMode, setReadingMode] = useState<"original" | "chinese" | "side">("original");
  const [modeDropdownOpen, setModeDropdownOpen] = useState(false);
  const [translatedText, setTranslatedText] = useState("");
  const [translating, setTranslating] = useState(false);

  useEffect(() => {
    if (!paperId) return;
    setLoading(true);
    api.getPaper(paperId).then((p) => {
      setPaper(p);
      setPdfUrl(api.getPdfUrl(paperId));
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [paperId]);

  const ANALYSIS_TYPES = ["one_summary", "background", "theory", "methods", "findings"];

  const loadAnalysis = useCallback(async () => {
    if (!paperId) return;
    setAnalysisLoading(true);
    setAnalysisError("");
    setAnalysis([]);
    setAnalysisProgress("");
    const results: any[] = [];
    let hasError = false;
    for (const atype of ANALYSIS_TYPES) {
      setAnalysisProgress(atype);
      try {
        const r = await api.getAnalysis(paperId, atype);
        if (r && !r.error) {
          results.push(r);
          setAnalysis([...results]);
        } else {
          hasError = true;
        }
      } catch (e) {
        hasError = true;
      }
    }
    if (results.length === 0 && hasError) {
      setAnalysisError("分析失败，请检查AI服务配置");
    }
    setAnalysisProgress("");
    setAnalysisLoading(false);
  }, [paperId]);

  useEffect(() => { loadAnalysis(); }, []);
  useEffect(() => {
    if (readingMode === "side" && !translatedText && !translating) translatePaper();
  }, [readingMode]);

  

  const sendMessage = useCallback(async () => {
    if (!chatInput.trim() || !paperId) return;
    const msg = chatInput;
    setChatInput("");
    setChatMsgs((prev) => [...prev, { role: "user", content: msg, citations: [] }]);
    setChatLoading(true);
    try {
      const r = await api.ask({ paper_id: paperId, message: msg });
      setChatMsgs((prev) => [...prev, { role: "assistant", content: r.content, citations: r.citations || [] }]);
    } catch (e: any) {
      setChatMsgs((prev) => [...prev, { role: "assistant", content: "Error: " + e.message, citations: [] }]);
    }
    setChatLoading(false);
  }, [chatInput, paperId]);

  const translatePaper = async () => {
    if (!paperId || translatedText) return;
    setTranslating(true);
    try {
      const resp = await fetch("http://localhost:8000/api/chat/translate-paper", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paper_id: paperId, message: "translate", session_id: "translate_" + paperId }),
      });
      if (!resp.ok) throw new Error(await resp.text());
      const data = await resp.json();
      if (data && data.content && data.content.length > 100) {
        setTranslatedText(data.content);
      } else {
        throw new Error("翻译内容太短");
      }
    } catch (e: any) {
      try {
        const r = await api.ask({ paper_id: paperId, message: "Translate this academic paper to Chinese completely.", session_id: "translate_fb_" + paperId });
        if (r && r.content) setTranslatedText(r.content);
      } catch {}
    }
    setTranslating(false);
  };




  if (loading) {
    return <div className="flex items-center justify-center min-h-screen text-gray-400">加载中...</div>;
  }
  if (!paper) {
    return <div className="flex items-center justify-center min-h-screen text-gray-400">论文未找到</div>;
  }

  const typeLabels: Record<string, string> = {
    one_summary: "一句话总结",
    background: "研究背景与问题",
    theory: "核心理论分析",
    methods: "研究方法分析",
    findings: "发现、贡献与局限",
  };

  const renderAnalysisContent = (a: any) => {
    const c = a.content || {};
    if (a.error) return <p className="text-red-500 text-xs">{a.error}</p>;
    switch (a.type) {
      case "one_summary":
        return <p className="text-sm leading-relaxed">{c.summary || "暂无"}</p>;
      case "background":
        return (
          <div className="space-y-2">
            <div><span className="text-xs font-medium text-gray-500">研究领域：</span><p className="text-sm">{c.research_field || "未明确"}</p></div>
            <div><span className="text-xs font-medium text-gray-500">研究缺口：</span><p className="text-sm text-amber-700 dark:text-amber-400">{c.research_gap || "未明确"}</p></div>
            <div><span className="text-xs font-medium text-gray-500">核心问题：</span><p className="text-sm font-medium">{c.research_question || "未明确"}</p></div>
          </div>
        );
      case "theory":
        return (
          <div className="space-y-3">
            {(c.theories || []).map((t: any, i: number) => (
              <div key={i} className="bg-white dark:bg-gray-800 rounded p-2 border-l-2 border-primary-400">
                <p className="font-medium text-sm">{t.name}</p>
                <p className="text-xs text-gray-400 mt-0.5">{t.source}</p>
                <p className="text-xs mt-1 text-gray-600 dark:text-gray-300">{t.definition}</p>
              </div>
            ))}
          </div>
        );
      case "methods":
        return (
          <div className="space-y-2">
            <div><span className="text-xs font-medium text-gray-500">研究设计：</span><p className="text-sm">{c.research_design || c.design || "未明确"}</p></div>
            <div><span className="text-xs font-medium text-gray-500">数据来源：</span><p className="text-sm">{c.data_source || "未明确"}</p></div>
            <div><span className="text-xs font-medium text-gray-500">样本：</span><p className="text-sm">{c.sample || c.sample_size || "未明确"}</p></div>
          </div>
        );
      case "findings":
        return (
          <div className="space-y-3">
            <div>
              <p className="text-xs font-medium text-gray-500 mb-1">核心发现</p>
              {(c.key_findings || []).map((f: any, i: number) => (
                <div key={i} className="flex gap-2 mb-1.5">
                  <span className="text-primary-500 text-xs mt-0.5">{i + 1}.</span>
                  <p className="text-sm">{typeof f === "string" ? f : f.finding || f.text || JSON.stringify(f)}</p>
                </div>
              ))}
            </div>
            {(c.limitations || []).length > 0 && (
              <div className="bg-amber-50 dark:bg-amber-900/10 rounded p-2">
                <p className="text-xs font-medium text-amber-700 dark:text-amber-400 mb-1">研究局限</p>
                {(c.limitations || []).map((l: any, i: number) => (
                  <p key={i} className="text-sm text-amber-800 dark:text-amber-300 mb-1">• {typeof l === "string" ? l : l.text || l.limitation || JSON.stringify(l)}</p>
                ))}
              </div>
            )}
          </div>
        );
      default:
        return null;
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950">
      <div className="sticky top-0 z-10 bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800 px-4 py-3 flex items-center gap-3">
        <a href="/library" className="p-1 hover:bg-gray-100 dark:hover:bg-gray-800 rounded"><ArrowLeft size={20} className="text-gray-500" /></a>
        <h1 className="text-sm font-medium truncate flex-1">{paper.title || paper.file_name}</h1>
        <span className="text-xs text-gray-400">{paper.page_count || "?"} p{paper.year ? " · " + paper.year : ""}</span>
      </div>
      <div className="max-w-6xl mx-auto px-4 py-6">
        <section className="mb-10">
          <h2 className="text-lg font-bold mb-1">AI 分析</h2>
          <p className="text-xs text-gray-400 mb-4">{paper.journal || "期刊未知"}{paper.journal ? " - " : ""}{paper.authors?.length > 0 ? paper.authors.map((a:any) => a.name).filter(Boolean).join(", ") : "作者未知"}{paper.year ? " (" + paper.year + ")" : ""}</p>
          {analysisLoading && (
            <div className="flex flex-col items-center py-12 text-gray-400">
              <svg className="animate-spin h-8 w-8 mb-3 text-primary-500" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
              <p className="text-sm">AI 分析生成中... {analysisProgress && "(" + analysisProgress + ")"}</p>
            </div>
          )}
          {analysis.length > 0 && (
            <div className="space-y-4">
              {analysis.map((a: any) => (
                <div key={a.type} className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-5">
                  <h3 className="text-sm font-bold text-gray-500 dark:text-gray-400 mb-3">{typeLabels[a.type] || a.type}</h3>
                  {renderAnalysisContent(a)}
                </div>
              ))}
            </div>
          )}
        </section>
        <div className="border-t border-gray-200 dark:border-gray-800 mb-6"></div>
        <section>
          <div className="flex items-center justify-between mb-4 px-4 sm:px-6">
            <h2 className="text-lg font-bold">文献阅读</h2>
            <div className="relative">
              <button onClick={() => setModeDropdownOpen(!modeDropdownOpen)}
                className="text-xs bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700 px-2.5 py-1.5 rounded-lg transition-colors">
                {readingMode === "original" ? "原文阅读" : readingMode === "chinese" ? "中文阅读" : "AI重点阅读"} ▼
              </button>
              {modeDropdownOpen && (
                <div className="absolute right-0 mt-1 z-20 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg py-1 min-w-[120px]">
                  <button onClick={() => { setReadingMode("original"); setModeDropdownOpen(false); }}
                    className={"block w-full text-left px-3 py-1.5 text-xs hover:bg-gray-50 dark:hover:bg-gray-800 " + (readingMode === "original" ? "text-primary-600 font-medium" : "text-gray-700 dark:text-gray-300")}>原文阅读</button>
                  <button onClick={async () => { setReadingMode("chinese"); setModeDropdownOpen(false); setTranslatedText(""); await translatePaper(); }}
                    className={"block w-full text-left px-3 py-1.5 text-xs hover:bg-gray-50 dark:hover:bg-gray-800 " + (readingMode === "chinese" ? "text-primary-600 font-medium" : "text-gray-700 dark:text-gray-300")}>中文阅读</button>
                  <button onClick={async () => { setReadingMode("side"); setModeDropdownOpen(false); setTranslatedText(""); await translatePaper(); }}
                    className={"block w-full text-left px-3 py-1.5 text-xs hover:bg-gray-50 dark:hover:bg-gray-800 " + (readingMode === "side" ? "text-primary-600 font-medium" : "text-gray-700 dark:text-gray-300")}>AI重点阅读</button>
                </div>
              )}
              {pdfUrl && (<a href={pdfUrl} target="_blank" className="ml-2 text-xs text-primary-600 hover:underline">进入阅读模式</a>)}
            </div>
          </div>
          {readingMode === "original" ? (
            pdfUrl ? <div className="-mx-4 sm:-mx-6"><iframe src={pdfUrl} className="w-full" style={{ border: "none", minHeight: "2000px" }} title="PDF Viewer" /></div> : <p className="text-gray-400 text-sm px-4 sm:px-6">PDF不可用</p>
          ) : readingMode === "chinese" ? (
            <div className="-mx-4 sm:-mx-6 min-h-[80vh] bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800">
              {translating ? (
                <div className="flex flex-col items-center justify-center py-20 text-gray-400">
                  <svg className="animate-spin h-10 w-10 mb-4 text-primary-500" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
                  <p className="text-sm font-medium">AI翻译中...</p>
                </div>
              ) : translatedText ? (
                <div className="p-6 overflow-y-auto max-h-[80vh]">
                  <div className="text-sm leading-relaxed text-gray-700 dark:text-gray-300">
                    {(() => {
                      let txt = translatedText.replace(/null\s*/gi, "").replace(/\uFFFD/g, "");
                      txt = txt.replace(/(PAGE\s*|p\.\s*|pp\.\s*)?(\d{2,4})(\s*)(?=[\n\r]|$)/gm, "【第$2页】");
                      const lines = txt.split("\n");
                      return lines.map((line: string, i: number) => {
                        const trimmed = line.trim();
                        if (!trimmed) return <p key={i} className="h-2"></p>;
                        
                        // Remove markdown symbols
                        const cleanLine = trimmed.replace(/^#+\s*/g, "").replace(/^\*{1,3}\s*/g, "").replace(/\*{1,3}$/g, "").replace(/^---+\s*/g, "").trim();
                        
                        // Detect heading levels by markdown prefix
                        const startsWithH1 = /^#\s/.test(trimmed);
                        const startsWithH2 = /^##\s/.test(trimmed);
                        const startsWithH3 = /^###\s/.test(trimmed);
                        
                        // Standard headings by content  
                        const isStdH1 = /^(\u6458\u8981|Abstract|\u5f15\u8a00|Introduction|\u6587\u732e\u7efc\u8ff0|\u7406\u8bba|Theory|\u65b9\u6cd5|Methods|Methodology|\u7ed3\u679c|Results|\u8ba8\u8bba|Discussion|\u7ed3\u8bba|Conclusion|\u53c2\u8003\u6587\u732e|References|\u611f\u8c22|Acknowledg|Keywords?|\u5173\u952e\u8bcd)$/i.test(cleanLine) && cleanLine.length < 40;
                        const isNumH2 = /^\d+\.\s+/.test(cleanLine) && cleanLine.length < 60;
                        const isNumH3 = /^\d+\.\d+\s+/.test(cleanLine) && cleanLine.length < 60;
                        const isFootnote = /^\u3010\u7b2c\d+\u9875\u3011/.test(trimmed) || /^\d+$/.test(trimmed);
                        
                        if (startsWithH1 || isStdH1) return <h2 key={i} className="text-lg font-bold text-gray-900 dark:text-gray-100 mt-6 mb-3 pb-1 border-b border-gray-300 dark:border-gray-700">{cleanLine}</h2>;
                        if (startsWithH2 || isNumH2) return <h3 key={i} className="text-base font-bold text-gray-800 dark:text-gray-200 mt-4 mb-2">{cleanLine}</h3>;
                        if (startsWithH3 || isNumH3) return <h4 key={i} className="text-sm font-semibold text-gray-700 dark:text-gray-300 mt-3 mb-1">{cleanLine}</h4>;
                        if (isFootnote) return <p key={i} className="text-xs text-gray-400 italic mt-1">{cleanLine}</p>;
                        
                        // Bold text (wrapped in **)
                        if (/^\*\*.+\*\*$/.test(trimmed) && cleanLine.length < 80) {
                          return <p key={i} className="font-semibold text-sm text-gray-800 dark:text-gray-200 mt-2">{cleanLine}</p>;
                        }
                        
                        return <p key={i} className="mb-1.5 leading-relaxed">{cleanLine}</p>;
                      });
                    })()}
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center py-20 text-gray-400"><p className="text-sm">点击“中文阅读”启动翻译</p></div>
              )}
            </div>
          ) : (
            <div className="-mx-4 sm:-mx-6 min-h-[80vh]">
              {translating ? (
                  <div className="flex items-center justify-center py-20 text-gray-400">
                    <svg className="animate-spin h-10 w-10 mb-4 text-primary-500" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
                    <p className="text-sm font-medium">AI学术翻译中...</p>
                  </div>
                ) : translatedText ? (
                  <PageViewer text={translatedText} paper={paper} pdfUrl={pdfUrl} />
                ) : (
                  <div className="flex items-center justify-center py-20 text-gray-400">
                    <p className="text-sm">正在准备AI重点阅读...</p>
                  </div>
                )}
            </div>
          )}
        </section>
      </div>
      <button onClick={() => setChatOpen(true)}
        className="fixed bottom-20 right-6 z-50 flex flex-col items-center gap-1 transition-all duration-200 hover:scale-110 active:scale-95"
        style={{ filter: "drop-shadow(0 4px 8px rgba(0,0,0,0.2))" }}>
        <img src="/shisa-icon.png" alt="狮萨" className="w-24 h-24" />
        <span className="text-[10px] font-bold text-gray-600 dark:text-gray-300 bg-white/80 dark:bg-gray-800/80 px-1.5 py-0.5 rounded-full">AI问答</span>
      </button>
    </div>
  );
}
