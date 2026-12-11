import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI,Request
from fastapi.middleware.cors import CORSMiddleware

from app.container import Container, build_container
from app.infrastructure.config.settings import Settings, get_settings
from app.interfaces.api.error_handlers import register_error_handlers
from app.interfaces.api.routes import emails, root, workspace
from app.infrastructure.database import Base, make_session_factory
from app.infrastructure import models  # noqa: F401 - registers ORM tables
from app.interfaces.api.security import register_security_headers

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Application factory (permite inyectar settings/fakes en las pruebas)."""
    settings = settings or get_settings()

    engine, session_factory = make_session_factory(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(bind=engine)
        if settings.bootstrap_admin_email and settings.bootstrap_admin_password.get_secret_value():
            from sqlalchemy import select
            from app.infrastructure.models import User
            from pwdlib import PasswordHash
            with session_factory() as db:
                email = settings.bootstrap_admin_email.lower()
                if not db.scalar(select(User).where(User.email == email)):
                    db.add(User(name="Administrador", email=email, password_hash=PasswordHash.recommended().hash(settings.bootstrap_admin_password.get_secret_value()), role="administrador"))
                    db.commit()
        yield
        engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=f"{settings.app_description}\n\nÚltima modificación: {settings.app_fechamod}",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.container = container or build_container(settings)
    app.state.session_factory = session_factory

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key"],
        max_age=600,
    )


    register_security_headers(app, settings.is_production)
    register_error_handlers(app)
    app.include_router(root.router)
    app.include_router(emails.router)
    app.include_router(workspace.router)
    return app
