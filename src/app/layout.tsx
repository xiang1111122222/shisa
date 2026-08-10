import type { Metadata } from "next";
import "./globals.css";
import AppLayout from "@/components/layout/AppLayout";

export const metadata: Metadata = {
  title: "\u72ee\u8428 - AI \u6587\u732e\u9605\u8bfb\u4e0e\u79d1\u7814\u52a9\u624b",
  description: "AI-powered literature reading and research assistant",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body>
        <AppLayout>{children}</AppLayout>
      </body>
    </html>
  );
}
