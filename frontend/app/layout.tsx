import type { Metadata } from "next";
import { PropsWithChildren } from "react";

import { NavBar } from "@/components/nav";
import { Providers } from "@/components/providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "US Stock Scanner",
  description: "TradingView screener dashboard for US swing trading."
};

export default function RootLayout({ children }: PropsWithChildren) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <div className="shell-bg" />
          <div className="app-shell">
            <NavBar />
            <main>{children}</main>
          </div>
        </Providers>
      </body>
    </html>
  );
}

