export type User = { id: number; name: string; email: string; role: string };
export function token() { return typeof window === "undefined" ? "" : localStorage.getItem("androdri_token") || ""; }
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { ...options, headers: { "Content-Type": "application/json", ...(token() ? { Authorization: `Bearer ${token()}` } : {}), ...options.headers }, cache: "no-store" });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || "No fue posible completar la solicitud");
  return body as T;
}
