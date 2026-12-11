import hashlib, secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.infrastructure.models import Payment, PasswordReset, Ticket, User
from app.domain.entities import Email

router = APIRouter(prefix="/api/v1", tags=["Workspace"])
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHash.recommended()
JWT_ALGORITHM = "HS256"

def db_session(request: Request):
    with request.app.state.session_factory() as db:
        yield db

def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(db_session),
):
    if not credentials:
        raise HTTPException(401, "Autenticación requerida")
    try:
        payload = jwt.decode(
            credentials.credentials,
            request.app.state.settings.jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise HTTPException(401, "Sesión inválida") from exc

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(401, "Sesión inválida")
    return user

def roles(*allowed):
    def check(user: User = Depends(current_user)):
        if user.role not in allowed: raise HTTPException(403, "No tienes permisos para esta acción")
        return user
    return check

def issue_token(user, secret):
    claims = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
    }
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)

class Register(BaseModel): name: str = Field(min_length=2, max_length=120); email: EmailStr; password: str = Field(min_length=10, max_length=128)
class Login(BaseModel): email: EmailStr; password: str = Field(min_length=1, max_length=128)
class ResetRequest(BaseModel): email: EmailStr
class ResetApply(BaseModel): token: str; password: str = Field(min_length=10, max_length=128)
class TicketInput(BaseModel): title: str = Field(min_length=3, max_length=180); description: str = Field(min_length=5, max_length=5000)
class TicketUpdate(BaseModel): title: str | None = Field(default=None, min_length=3, max_length=180); description: str | None = Field(default=None, min_length=5, max_length=5000)
class StatusUpdate(BaseModel): status: Literal["pendiente", "realizando", "finalizado"]
class PaymentInput(BaseModel): user_id: int; amount: Decimal = Field(gt=0); currency: str = Field(default="COP", min_length=3, max_length=3); description: str = Field(min_length=2, max_length=240); status: Literal["pendiente", "pagado", "fallido"] = "pendiente"
class PaymentStatus(BaseModel): status: Literal["pagado", "fallido"]
class ManagedUser(BaseModel): name: str = Field(min_length=2, max_length=120); email: EmailStr; password: str = Field(min_length=10, max_length=128); role: Literal["administrador", "soporte"]

@router.post("/users", status_code=201)
def create_managed_user(data: ManagedUser, user: User = Depends(roles("administrador")), db: Session = Depends(db_session)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)): raise HTTPException(409, "El correo ya está registrado")
    created = User(name=data.name, email=email, password_hash=hasher.hash(data.password), role=data.role)
    db.add(created); db.commit(); db.refresh(created)
    return {"id": created.id, "name": created.name, "email": created.email, "role": created.role}

@router.post("/auth/register", status_code=201)
def register(data: Register, request: Request, db: Session = Depends(db_session)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)): raise HTTPException(409, "El correo ya está registrado")
    user = User(name=data.name, email=email, password_hash=hasher.hash(data.password), role="usuario")
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": issue_token(user, request.app.state.settings.jwt_secret), "token_type": "bearer", "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}

@router.post("/auth/login")
def login(data: Login, request: Request, db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not hasher.verify(data.password, user.password_hash): raise HTTPException(401, "Correo o contraseña incorrectos")
    return {"access_token": issue_token(user, request.app.state.settings.jwt_secret), "token_type": "bearer", "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}

@router.post("/auth/forgot-password")
async def forgot(data: ResetRequest, request: Request, db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    result = {"message": "Si el correo existe, recibirás instrucciones para restablecer la contraseña."}
    if user:
        raw = secrets.token_urlsafe(32); digest = hashlib.sha256(raw.encode()).hexdigest()
        db.add(PasswordReset(user_id=user.id, token_hash=digest, expires_at=datetime.now(timezone.utc) + timedelta(minutes=30))); db.commit()
        settings = request.app.state.settings
        if settings.smtp_host and settings.smtp_username and settings.smtp_password.get_secret_value() and settings.allowed_sender_domains_set:
            domain = sorted(settings.allowed_sender_domains_set)[0]
            link = f"{settings.frontend_url.rstrip('/')}/recuperar?token={raw}"
            try:
                await request.app.state.container.send_email.execute(Email(receptor=user.email, emisor=f"no-reply@{domain}", asunto="Restablece tu contraseña de Androdri", mensaje=f"Usa este enlace para cambiar tu contraseña. Vence en 30 minutos: {link}"), client_key=f"password-reset:{user.id}")
            except Exception:
                # Keep the response indistinguishable for existing and missing accounts.
                pass
        elif not settings.is_production:
            result["reset_token"] = raw
    return result

@router.post("/auth/reset-password")
def reset(data: ResetApply, db: Session = Depends(db_session)):
    digest = hashlib.sha256(data.token.encode()).hexdigest(); reset_row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == digest, PasswordReset.used_at.is_(None)))
    now = datetime.now(timezone.utc)
    if not reset_row or (reset_row.expires_at.replace(tzinfo=timezone.utc) if reset_row.expires_at.tzinfo is None else reset_row.expires_at) < now: raise HTTPException(400, "Token inválido o vencido")
    user = db.get(User, reset_row.user_id); user.password_hash = hasher.hash(data.password); reset_row.used_at = now; db.commit()
    return {"message": "Contraseña actualizada"}

def ticket_out(t): return {"id": t.id, "title": t.title, "description": t.description, "status": t.status, "owner_id": t.owner_id, "owner_name": t.owner.name, "support_id": t.support_id, "support_name": t.support.name if t.support else None, "created_at": t.created_at, "updated_at": t.updated_at}

@router.get("/tickets")
def list_tickets(user: User = Depends(current_user), db: Session = Depends(db_session)):
    q = select(Ticket).order_by(Ticket.created_at.desc())
    if user.role == "usuario": q = q.where(Ticket.owner_id == user.id)
    return [ticket_out(t) for t in db.scalars(q).all()]

@router.post("/tickets", status_code=201)
def create_ticket(data: TicketInput, user: User = Depends(current_user), db: Session = Depends(db_session)):
    if user.role != "usuario": raise HTTPException(403, "Solo usuarios pueden crear tickets")
    t = Ticket(**data.model_dump(), owner_id=user.id); db.add(t); db.commit(); db.refresh(t); return ticket_out(t)

@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, data: TicketUpdate, user: User = Depends(current_user), db: Session = Depends(db_session)):
    t = db.get(Ticket, ticket_id)
    if not t: raise HTTPException(404, "Ticket no encontrado")
    if user.role not in ("administrador", "usuario") or (user.role == "usuario" and t.owner_id != user.id): raise HTTPException(403, "Sin permisos")
    if t.support_id is not None: raise HTTPException(409, "El ticket ya fue tomado por soporte y está bloqueado")
    for k, v in data.model_dump(exclude_unset=True).items(): setattr(t, k, v)
    db.commit(); db.refresh(t); return ticket_out(t)

@router.delete("/tickets/{ticket_id}", status_code=204)
def delete_ticket(ticket_id: int, user: User = Depends(current_user), db: Session = Depends(db_session)):
    t = db.get(Ticket, ticket_id)
    if not t: raise HTTPException(404, "Ticket no encontrado")
    if user.role not in ("administrador", "usuario") or (user.role == "usuario" and t.owner_id != user.id): raise HTTPException(403, "Sin permisos")
    if t.support_id is not None: raise HTTPException(409, "El ticket ya fue tomado por soporte y está bloqueado")
    db.delete(t); db.commit()

@router.post("/tickets/{ticket_id}/claim")
def claim_ticket(ticket_id: int, user: User = Depends(roles("soporte", "administrador")), db: Session = Depends(db_session)):
    result = db.execute(update(Ticket).where(Ticket.id == ticket_id, Ticket.support_id.is_(None)).values(support_id=user.id, status="realizando"))
    if not result.rowcount:
        if not db.get(Ticket, ticket_id): raise HTTPException(404, "Ticket no encontrado")
        raise HTTPException(409, "El ticket ya fue tomado")
    db.commit(); t = db.get(Ticket, ticket_id); return ticket_out(t)

@router.patch("/tickets/{ticket_id}/status")
def update_status(ticket_id: int, data: StatusUpdate, user: User = Depends(roles("soporte", "administrador")), db: Session = Depends(db_session)):
    t = db.get(Ticket, ticket_id)
    if not t: raise HTTPException(404, "Ticket no encontrado")
    if user.role == "soporte" and t.support_id != user.id: raise HTTPException(403, "Solo puedes actualizar tickets asignados a ti")
    t.status = data.status; db.commit(); db.refresh(t); return ticket_out(t)

@router.get("/dashboard/tickets")
def tickets_dashboard(user: User = Depends(current_user), db: Session = Depends(db_session)):
    q = select(Ticket)
    if user.role == "usuario": q = q.where(Ticket.owner_id == user.id)
    rows = db.scalars(q).all(); counts = {s: sum(t.status == s for t in rows) for s in ("pendiente", "realizando", "finalizado")}
    return {"total": len(rows), **counts}

@router.post("/payments", status_code=201)
def create_payment(data: PaymentInput, user: User = Depends(roles("administrador")), db: Session = Depends(db_session)):
    if not db.get(User, data.user_id): raise HTTPException(404, "Usuario no encontrado")
    p = Payment(**data.model_dump()); db.add(p); db.commit(); db.refresh(p); return payment_out(p)

@router.patch("/payments/{payment_id}/status")
def update_payment_status(payment_id: int, data: PaymentStatus, user: User = Depends(roles("administrador")), db: Session = Depends(db_session)):
    p = db.get(Payment, payment_id)
    if not p: raise HTTPException(404, "Pago no encontrado")
    p.status = data.status
    p.paid_at = datetime.now(timezone.utc) if data.status == "pagado" else None
    db.commit(); db.refresh(p); return payment_out(p)

def payment_out(p): return {"id": p.id, "user_id": p.user_id, "user_name": p.user.name, "amount": float(p.amount), "currency": p.currency, "status": p.status, "description": p.description, "paid_at": p.paid_at, "created_at": p.created_at}

@router.get("/payments")
def list_payments(user: User = Depends(current_user), db: Session = Depends(db_session)):
    if user.role == "soporte": return []
    if user.role not in ("usuario", "administrador"): raise HTTPException(403, "Sin permisos")
    q = select(Payment).order_by(Payment.created_at.desc())
    if user.role == "usuario": q = q.where(Payment.user_id == user.id)
    return [payment_out(p) for p in db.scalars(q).all()]

@router.get("/dashboard/payments")
def payments_dashboard(user: User = Depends(current_user), db: Session = Depends(db_session)):
    if user.role == "soporte": return {"count": 0, "paid_count": 0, "pending_count": 0, "paid_total": 0, "monthly": []}
    if user.role not in ("usuario", "administrador"): raise HTTPException(403, "Sin permisos")
    q = select(Payment)
    if user.role == "usuario": q = q.where(Payment.user_id == user.id)
    rows = db.scalars(q).all(); paid = [p for p in rows if p.status == "pagado"]
    monthly = {}
    for p in paid:
        when = p.paid_at or p.created_at; key = when.strftime("%Y-%m"); monthly[key] = monthly.get(key, 0) + float(p.amount)
    return {"count": len(rows), "paid_count": len(paid), "pending_count": sum(p.status == "pendiente" for p in rows), "paid_total": sum(float(p.amount) for p in paid), "monthly": [{"month": k, "total": v} for k, v in sorted(monthly.items())]}
