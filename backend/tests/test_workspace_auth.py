from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.container import Container
from app.main import create_app


def test_workspace_accepts_valid_sessions_and_rejects_expired_tokens(
    settings, use_case, tmp_path
):
    settings = settings.model_copy(
        update={"database_url": f"sqlite:///{(tmp_path / 'workspace.db').as_posix()}"}
    )
    app = create_app(settings, Container(send_email=use_case))
    credentials = {"email": "workspace@example.com", "password": "test-password-123"}
    tickets_url = "/api/v1/tickets"

    with TestClient(app) as client:
        register = client.post(
            "/api/v1/auth/register", json={"name": "Usuario de prueba", **credentials}
        )
        assert register.status_code == 201
        login = client.post("/api/v1/auth/login", json=credentials)
        assert login.status_code == 200
        session = login.json()

        headers = {"Authorization": f"Bearer {session['access_token']}"}
        assert client.get(tickets_url, headers=headers).status_code == 200

        expired_token = jwt.encode(
            {
                "sub": str(session["user"]["id"]),
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            settings.jwt_secret,
            algorithm="HS256",
        )
        headers = {"Authorization": f"Bearer {expired_token}"}
        assert client.get(tickets_url, headers=headers).status_code == 401
