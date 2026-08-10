const API_BASE = (process.env.NEXT_PUBLIC_BACKEND_URL || "").replace(/\/+$/, "") + "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const url = API_BASE + path;
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error("API " + res.status + ": " + err);
  }
  return res.json();
}

export const api = {
  listPapers: (params?: any) => {
    const q = new URLSearchParams();
    if (params) { Object.entries(params).forEach(([k,v]) => { if (v) q.set(k, String(v)); }); }
    return request<any>("/papers?" + q.toString());
  },
  getPaper: (id: string) => request<any>("/papers/" + id),
  updatePaper: (id: string, data: any) => request<any>("/papers/" + id, { method: "PATCH", body: JSON.stringify(data) }),
  deletePaper: (id: string) => request<any>("/papers/" + id, { method: "DELETE" }),
  uploadPaper: async (file: File) => {
    const form = new FormData(); form.append("file", file);
    const res = await fetch(API_BASE + "/papers/upload", { method: "POST", body: form });
    if (!res.ok) throw new Error(await res.text()); return res.json();
  },
  getPdfUrl: (id: string) => API_BASE + "/papers/" + id + "/pdf",
  getReadingState: (pid: string) => request<any>("/papers/" + pid + "/reading"),
  updateReadingState: (pid: string, data: any) => request<any>("/papers/" + pid + "/reading", { method: "PUT", body: JSON.stringify(data) }),
  listTags: () => request<any[]>("/tags"),
  createTag: (data: any) => request<any>("/tags", { method: "POST", body: JSON.stringify(data) }),
  deleteTag: (id: string) => request<any>("/tags/" + id, { method: "DELETE" }),
  assignTags: (paperId: string, tagIds: string[]) => request<any>("/tags/assign", { method: "PUT", body: JSON.stringify({ paper_id: paperId, tag_ids: tagIds }) }),
  getAnalysis: (pid: string, type: string) => request<any>("/analysis/" + pid + "/" + type),
  getAllAnalysis: (pid: string) => request<any[]>("/analysis/" + pid + "/all"),
  refreshAnalysis: (pid: string) => request<any>("/analysis/" + pid + "/refresh", { method: "POST" }),
  ask: (data: any) => request<any>("/chat/ask", { method: "POST", body: JSON.stringify(data) }),
  summarize: (data: any) => request<any>("/chat/summarize", { method: "POST", body: JSON.stringify(data) }),
  translate: (data: any) => request<any>("/chat/translate", { method: "POST", body: JSON.stringify(data) }),
  translatePaper: (data: any) => request<any>("/chat/translate-paper", { method: "POST", body: JSON.stringify(data) }),
  pageReading: (data: any) => request<any>("/chat/page-reading", { method: "POST", body: JSON.stringify(data) }),
  multiPaperChat: (data: any) => request<any>("/chat/multi-paper", { method: "POST", body: JSON.stringify(data) }),
  search: (q: string) => request<any>("/search?q=" + encodeURIComponent(q)),
  getCitation: (pid: string, style?: string) => request<any>("/citations/" + pid + (style ? "?style=" + style : "")),
  batchCitations: (ids: string[]) => request<any[]>("/citations/batch", { method: "POST", body: JSON.stringify(ids) }),
  generateMatrix: (ids: string[]) => request<any>("/matrix/generate", { method: "POST", body: JSON.stringify({ paper_ids: ids }) }),
  crossAnalysis: (ids: string[]) => request<any>("/research/cross-analysis", { method: "POST", body: JSON.stringify({ paper_ids: ids }) }),
  conflictAnalysis: (ids: string[]) => request<any>("/research/conflict-analysis", { method: "POST", body: JSON.stringify({ paper_ids: ids }) }),
  researchAssist: (data: any) => request<any>("/research/assist", { method: "POST", body: JSON.stringify(data) }),
  health: () => request<{ status: string }>("/health"),
};
