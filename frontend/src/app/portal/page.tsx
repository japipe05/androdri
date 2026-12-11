"use client";
import Link from "next/link";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { api, type User } from "@/infrastructure/workspaceApi";
type Ticket={id:number;title:string;description:string;status:string;owner_name:string;support_id:number|null;support_name:string|null;created_at:string};type Payment={id:number;amount:number;currency:string;status:string;description:string;created_at:string};type TD={total:number;pendiente:number;realizando:number;finalizado:number};type PD={count:number;paid_count:number;pending_count:number;paid_total:number;monthly:{month:string;total:number}[]};
const stateLabel:Record<string,string>={pendiente:"Pendiente",realizando:"Realizando",finalizado:"Finalizado"};
function subscribeToStorage(onChange: () => void) {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

export default function Portal() {
  const router = useRouter();
  const rawUser = useSyncExternalStore(
    subscribeToStorage,
    () => localStorage.getItem("androdri_user"),
    () => null,
  );
  const user: User | null = rawUser ? JSON.parse(rawUser) : null;
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [td, setTd] = useState<TD>({ total: 0, pendiente: 0, realizando: 0, finalizado: 0 });
  const [pd, setPd] = useState<PD>({ count: 0, paid_count: 0, pending_count: 0, paid_total: 0, monthly: [] });
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [amount, setAmount] = useState("");
  const [userId, setUserId] = useState("");
  const [paymentDescription, setPaymentDescription] = useState("");

  const load = useCallback(() => {
    return Promise.all([
      api<Ticket[]>("/tickets"),
      api<TD>("/dashboard/tickets"),
      api<Payment[]>("/payments"),
      api<PD>("/dashboard/payments"),
    ])
      .then(([ticketList, ticketDash, paymentList, paymentDash]) => {
        setTickets(ticketList);
        setTd(ticketDash);
        setPayments(paymentList);
        setPd(paymentDash);
      })
      .catch((e: Error) => {
        setError(e.message);
        if (e.message.includes("Autenticación") || e.message.includes("Sesión")) router.push("/login");
      });
  }, [router]);

  useEffect(() => {
    if (!localStorage.getItem("androdri_token")) {
      router.push("/login");
      return;
    }
    void load();
  }, [load, router]);
async function action(path:string,method="POST",body?:unknown){setError("");setNotice("");try{await api(path,{method,...(body?{body:JSON.stringify(body)}:{})});setNotice("Cambios guardados correctamente.");await load()}catch(e){setError((e as Error).message)}}
async function createTicket(e:React.FormEvent){e.preventDefault();await action("/tickets","POST",{title,description});setTitle("");setDescription("")}
async function makePayment(e:React.FormEvent){e.preventDefault();await action("/payments","POST",{user_id:Number(userId),amount:Number(amount),currency:"COP",description:paymentDescription,status:"pendiente"});setAmount("");setPaymentDescription("")}
const maxMonth=Math.max(1,...pd.monthly.map(m=>m.total));return <main className="portal-page"><div className="portal-shell"><header className="portal-header"><div><span className="eyebrow">CENTRO DE SERVICIO</span><h1>Hola, {user?.name||""}</h1><p>Tu espacio de soporte y seguimiento financiero.</p></div><div className="header-actions"><span className="role-badge">{user?.role}</span><button className="quiet-button" onClick={()=>{localStorage.removeItem("androdri_token");localStorage.removeItem("androdri_user");router.push("/login")}}>Cerrar sesión</button></div></header>
{notice&&<div className="notice">{notice}</div>}{error&&<div className="notice error">{error}</div>}
<section><div className="section-heading"><div><span className="eyebrow">TICKETS</span><h2>Resumen de solicitudes</h2></div></div><div className="metric-grid"><Metric label="Total tickets" value={td.total} color="blue"/><Metric label="Pendientes" value={td.pendiente} color="amber"/><Metric label="Realizando" value={td.realizando} color="violet"/><Metric label="Finalizados" value={td.finalizado} color="green"/></div><div className="bar-card"><div className="bar-title">Tickets por estado</div><div className="chart-bars">{[["Pendiente",td.pendiente,"#e9a23b"],["Realizando",td.realizando,"#8774d6"],["Finalizado",td.finalizado,"#39a985"]].map(([label,value,color])=><div className="chart-column" key={String(label)}><div className="bar-track"><div style={{height:`${Math.max(5,Number(value)/Math.max(1,td.total)*100)}%`,background:String(color)}}/></div><strong>{String(value)}</strong><small>{String(label)}</small></div>)}</div></div>
{user?.role==="usuario"&&<form className="ticket-create" onSubmit={createTicket}><div><span className="eyebrow">NUEVA SOLICITUD</span><h3>¿En qué podemos ayudarte?</h3></div><label>Asunto<input required minLength={3} value={title} onChange={e=>setTitle(e.target.value)}/></label><label>Describe el problema<textarea required minLength={5} rows={3} value={description} onChange={e=>setDescription(e.target.value)}/></label><button className="primary-button">Crear ticket</button></form>}
<div className="section-heading"><div><span className="eyebrow">SEGUIMIENTO</span><h2>{user?.role==="usuario"?"Mis tickets":"Tickets de soporte"}</h2></div></div><div className="ticket-list">{tickets.map(t=><article className="ticket-card" key={t.id}><div className="ticket-top"><span className={`status-pill status-${t.status}`}>{stateLabel[t.status]||t.status}</span><span>#{t.id} · {new Date(t.created_at).toLocaleDateString("es-CO")}</span></div><h3>{t.title}</h3><p>{t.description}</p><div className="ticket-bottom"><span>{user?.role!=="usuario"?`Solicitante: ${t.owner_name}`:""}{t.support_name?` · Soporte: ${t.support_name}`:""}</span>{(user?.role==="soporte"||user?.role==="administrador")&&<div className="ticket-buttons">{!t.support_id&&<button className="small-button" onClick={()=>action(`/tickets/${t.id}/claim`)}>Tomar caso</button>}{t.support_id===user?.id&&t.status!=="finalizado"&&<button className="small-button" onClick={()=>action(`/tickets/${t.id}/status`,"PATCH",{status:t.status==="pendiente"?"realizando":"finalizado"})}>Marcar {t.status==="pendiente"?"realizando":"finalizado"}</button>}</div>}{user?.role==="usuario"&&!t.support_id&&<div className="ticket-buttons"><button className="small-button" onClick={()=>{const next=prompt("Nuevo asunto",t.title);if(next)action(`/tickets/${t.id}`,"PATCH",{title:next})}}>Editar</button><button className="small-button danger-button" onClick={()=>{if(confirm("¿Eliminar este ticket?"))action(`/tickets/${t.id}`,"DELETE")}}>Eliminar</button></div>}</div></article>)}{tickets.length===0&&<div className="empty-card">Aún no hay tickets para mostrar.</div>}</div></section>
<section className="payment-section"><div className="section-heading"><div><span className="eyebrow">PAGOS</span><h2>Resumen de pagos</h2></div></div><div className="metric-grid payment-metrics"><Metric label="Pagos registrados" value={pd.count} color="blue"/><Metric label="Pagados" value={pd.paid_count} color="green"/><Metric label="Pendientes" value={pd.pending_count} color="amber"/><Metric label="Total recaudado" value={pd.paid_total.toLocaleString("es-CO",{style:"currency",currency:"COP",maximumFractionDigits:0})} color="violet"/></div><div className="bar-card"><div className="bar-title">Pagos mensuales · valores pagados</div><div className="monthly-chart">{pd.monthly.map(m=><div className="month-row" key={m.month}><span>{m.month}</span><div className="month-track"><div style={{width:`${Math.max(2,m.total/maxMonth*100)}%`}}/></div><strong>{m.total.toLocaleString("es-CO")} COP</strong></div>)}{pd.monthly.length===0&&<p className="muted">Los pagos completados aparecerán aquí por mes.</p>}</div></div>
{user?.role==="administrador"&&<form className="ticket-create payment-form" onSubmit={makePayment}><div><span className="eyebrow">REGISTRO ADMINISTRATIVO</span><h3>Registrar un pago</h3></div><label>ID de usuario<input type="number" min="1" required value={userId} onChange={e=>setUserId(e.target.value)}/></label><label>Valor en COP<input type="number" min="1" required value={amount} onChange={e=>setAmount(e.target.value)}/></label><label>Concepto<input required value={paymentDescription} onChange={e=>setPaymentDescription(e.target.value)}/></label><button className="primary-button">Registrar pago pendiente</button></form>}
<div className="section-heading"><div><span className="eyebrow">HISTORIAL</span><h2>{user?.role==="usuario"?"Mis pagos":"Pagos registrados"}</h2></div></div><div className="payment-list">{payments.map(p=><article className="payment-row" key={p.id}><div><strong>{p.description}</strong><small>{new Date(p.created_at).toLocaleDateString("es-CO")}</small></div><strong>{p.amount.toLocaleString("es-CO")} {p.currency}</strong><span className={`status-pill status-${p.status}`}>{p.status}</span>{user?.role==="administrador"&&p.status==="pendiente"&&<button className="small-button" onClick={()=>action(`/payments/${p.id}/status`,"PATCH",{status:"pagado"})}>Marcar pagado</button>}</article>)}{payments.length===0&&<div className="empty-card">No hay pagos registrados.</div>}</div></section><footer className="portal-footer"><Link href="/">Androdri S.A.S.</Link><span>Portal de servicio · {new Date().getFullYear()}</span></footer></div></main>}
function Metric({label,value,color}:{label:string;value:string|number;color:string}){return <article className={`metric-card metric-${color}`}><span>{label}</span><strong>{value}</strong></article>}
