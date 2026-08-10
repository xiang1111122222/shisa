import { create } from "zustand";

interface UIStore {
  darkMode: boolean;
  sidebarOpen: boolean;
  toggleDarkMode: () => void;
  toggleSidebar: () => void;
  setSidebarOpen: (v: boolean) => void;
}

export const useUIStore = create<UIStore>((set) => ({
  darkMode: false,
  sidebarOpen: true,
  toggleDarkMode: () => set((s) => {
    const v = !s.darkMode;
    if (typeof document !== 'undefined') document.documentElement.classList.toggle('dark', v);
    return { darkMode: v };
  }),
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  setSidebarOpen: (v) => set({ sidebarOpen: v }),
}));

interface ReaderStore {
  currentPage: number;
  zoomLevel: number;
  selectedText: string;
  assistantTab: 'chat' | 'analysis' | 'summary' | 'notes';
  setCurrentPage: (p: number) => void;
  setZoomLevel: (z: number) => void;
  setSelectedText: (t: string) => void;
  setAssistantTab: (t: 'chat' | 'analysis' | 'summary' | 'notes') => void;
}

export const useReaderStore = create<ReaderStore>((set) => ({
  currentPage: 1,
  zoomLevel: 1.0,
  selectedText: '',
  assistantTab: 'chat',
  setCurrentPage: (p) => set({ currentPage: p }),
  setZoomLevel: (z) => set({ zoomLevel: z }),
  setSelectedText: (t) => set({ selectedText: t }),
  setAssistantTab: (t) => set({ assistantTab: t }),
}));
