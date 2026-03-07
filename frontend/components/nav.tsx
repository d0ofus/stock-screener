"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "Dashboard" },
  { href: "/presets", label: "Preset Builder" },
  { href: "/watchlists", label: "Watchlists" },
  { href: "/tradingview", label: "TradingView Sync" },
  { href: "/grid", label: "Chart Grid" }
];

export function NavBar() {
  const pathname = usePathname();

  return (
    <header className="nav-shell">
      <div className="nav-brand">
        <span className="brand-dot" />
        US Swing Scanner
      </div>
      <nav className="nav-links">
        {links.map((item) => (
          <Link key={item.href} href={item.href} className={pathname === item.href ? "active" : ""}>
            {item.label}
          </Link>
        ))}
      </nav>
      <div className="nav-right" />
    </header>
  );
}
