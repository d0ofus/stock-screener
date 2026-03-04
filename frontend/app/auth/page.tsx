"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { api, setToken } from "@/lib/api";

export default function AuthPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("trader@example.com");
  const [password, setPassword] = useState("password123");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true);
    setError(null);
    try {
      const response =
        mode === "login" ? await api.login(email, password) : await api.register(email, password);
      setToken(response.access_token);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Auth failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="card" style={{ maxWidth: 460 }}>
      <h2>Authentication</h2>
      <p className="muted">Use single-user mode env defaults or register your own account.</p>
      <div className="stack">
        <label>
          Email
          <input value={email} onChange={(event) => setEmail(event.target.value)} />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <div className="row">
          <button className="btn primary" onClick={submit} disabled={loading}>
            {loading ? "Working..." : mode === "login" ? "Login" : "Register"}
          </button>
          <button
            className="btn ghost"
            onClick={() => setMode(mode === "login" ? "register" : "login")}
            disabled={loading}
          >
            {mode === "login" ? "Need account?" : "Have account?"}
          </button>
        </div>
        {error ? <div className="badge danger">{error}</div> : null}
      </div>
    </section>
  );
}

