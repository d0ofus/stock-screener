"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { clearToken, getToken } from "@/lib/api";

const links = [
  { href: "/", label: "Dashboard" },
  { href: "/presets", label: "Preset Builder" },
  { href: "/watchlists", label: "Watchlists" },
  { href: "/grid", label: "Chart Grid" }
];

export function NavBar() {
  const pathname = usePathname();
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    setHasToken(!!getToken());
  }, [pathname]);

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
      <div className="nav-right">
        {!hasToken ? (
          <Link className="btn ghost" href="/auth">
            Login
          </Link>
        ) : (
          <button
            className="btn ghost"
            onClick={() => {
              clearToken();
              window.location.href = "/auth";
            }}
          >
            Logout
          </button>
        )}
      </div>
    </header>
  );
}
