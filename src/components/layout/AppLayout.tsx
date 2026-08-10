"use client";
import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useUIStore } from "@/store/paperStore";
import { BookOpen, Library, Upload, Beaker, Search, GitCompare, FileText, Sun, Moon, Menu } from "lucide-react";

const navItems = [
  { href: "/", label: "Dashboard", icon: BookOpen },
  { href: "/library", label: "论文库", icon: Library },
  { href: "/papers/upload", label: "文献阅读", icon: Upload },
  { href: "/citations", label: "标准引用", icon: FileText },
  { href: "/matrix", label: "文献矩阵", icon: GitCompare },
  { href: "/research", label: "科研助手", icon: Beaker },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { darkMode, sidebarOpen, toggleDarkMode, toggleSidebar } = useUIStore();
  const isReaderPage = pathname?.startsWith("/papers/") && pathname !== "/papers/upload";

  const sidebarWidth = sidebarOpen ? "w-60" : "w-16";
  const sidebarLinkActive = "bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300 font-medium";
  const sidebarLinkInactive = "text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800";

  return (
    <div className="flex h-screen overflow-hidden">
      {!isReaderPage && (
        <aside className={sidebarWidth + " bg-white dark:bg-gray-900 border-r border-gray-200 dark:border-gray-800 flex flex-col transition-all duration-200 flex-shrink-0"}>
          <div className="flex items-center h-14 px-4 border-b border-gray-200 dark:border-gray-800">
            <button onClick={toggleSidebar} className="p-1 hover:bg-gray-100 dark:hover:bg-gray-800 rounded">
              <Menu size={20} />
            </button>
            {sidebarOpen && <span className="ml-3 font-bold text-lg">狮萨</span>}
          </div>
          <nav className="flex-1 py-2 space-y-1 px-2">
            {navItems.map((item) => {
              const active = pathname === item.href;
              return (
                <Link key={item.href} href={item.href}
                  className={"flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors " + (active ? sidebarLinkActive : sidebarLinkInactive)}>
                  <item.icon size={20} />
                  {sidebarOpen && <span>{item.label}</span>}
                </Link>
              );
            })}
          </nav>
          <div className="p-3 border-t border-gray-200 dark:border-gray-800">
            <button onClick={toggleDarkMode} className="flex items-center gap-2 px-3 py-2 w-full rounded-lg text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800">
              {darkMode ? <Sun size={18} /> : <Moon size={18} />}
              {sidebarOpen && <span>{darkMode ? "浅色模式" : "深色模式"}</span>}
            </button>
          </div>
        </aside>
      )}
      <main className="flex-1 overflow-auto bg-gray-50 dark:bg-gray-950">
        {children}
      </main>
    </div>
  );
}
