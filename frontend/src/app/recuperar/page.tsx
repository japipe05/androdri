"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { api } from "@/infrastructure/workspaceApi";

export default function RecoverPage() {
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [editedToken, setToken] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const token = editedToken ?? searchParams.get("token") ?? "";

  async function request(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const response = await api<{ message: string; reset_token?: string }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMsg(response.message);
      if (response.reset_token) setToken(response.reset_token);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function reset(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const response = await api<{ message: string }>("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, password }),
      });
      setMsg(response.message);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <span className="eyebrow">RECUPERAR ACCESO</span>
        <h1>Restablecer contraseña</h1>
        <p>Solicita un enlace y sigue las instrucciones para crear una nueva contraseña.</p>
        {msg && <div className="notice">{msg}</div>}
        {error && <div className="notice error">{error}</div>}
        <form onSubmit={request}>
          <label>
            Correo electrónico
            <input type="email" required value={email} onChange={e => setEmail(e.target.value)} />
          </label>
          <button className="primary-button">Solicitar recuperación</button>
        </form>
        {token && (
          <form className="reset-form" onSubmit={reset}>
            <label>
              Token de recuperación
              <input required value={token} onChange={e => setToken(e.target.value)} />
            </label>
            <label>
              Nueva contraseña
              <input type="password" minLength={10} required value={password} onChange={e => setPassword(e.target.value)} />
            </label>
            <button className="primary-button">Guardar contraseña</button>
          </form>
        )}
        <div className="auth-links"><Link href="/login">Volver al inicio de sesión</Link></div>
      </section>
    </main>
  );
}
