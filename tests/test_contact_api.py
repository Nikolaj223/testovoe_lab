from dataclasses import replace

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_root_serves_frontend_and_api_index_points_to_docs(tmp_path):
    settings = replace(
        Settings.from_env(),
        data_dir=tmp_path,
        logs_dir=tmp_path / "logs",
        request_log_file=tmp_path / "logs" / "requests.log",
        app_log_file=tmp_path / "logs" / "app.log",
        mailbox_dir=tmp_path / "mailbox",
        openai_api_key=None,
    )
    app = create_app(settings)
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Developer Contact API" in response.text

    api_index = client.get("/api")
    assert api_index.status_code == 200
    assert api_index.json()["status"] == "ok"
    assert api_index.json()["health"] == "/api/health"
    assert api_index.json()["docs"] == "/docs"


def test_contact_flow_uses_ai_fallback_and_file_mail(tmp_path):
    settings = replace(
        Settings.from_env(),
        data_dir=tmp_path,
        logs_dir=tmp_path / "logs",
        request_log_file=tmp_path / "logs" / "requests.log",
        app_log_file=tmp_path / "logs" / "app.log",
        mailbox_dir=tmp_path / "mailbox",
        openai_api_key=None,
        mail_transport="file",
        rate_limit_requests=20,
        admin_token="test-admin-token",
    )
    app = create_app(settings)
    client = TestClient(app)

    payload = {
        "name": "Nikolay Ivanov",
        "phone": "+79991234567",
        "email": "nikolay@example.com",
        "comment": "Хочу обсудить backend-интеграцию с AI и очередями.",
        "source_page": "/",
    }

    first = client.post("/api/contact", json=payload, headers={"Idempotency-Key": "contact-1"})
    assert first.status_code == 201
    body = first.json()
    assert body["status"] == "completed"
    assert body["ai"]["fallback_used"] is True
    assert body["delivery"]["status"] == "sent"
    assert len(list((tmp_path / "mailbox").glob("*.eml"))) == 2

    duplicate = client.post("/api/contact", json=payload, headers={"Idempotency-Key": "contact-1"})
    assert duplicate.status_code == 200
    assert duplicate.json()["deduplicated"] is True
    assert duplicate.json()["contact_id"] == body["contact_id"]

    metrics = client.get("/api/metrics", headers={"X-Admin-Token": "test-admin-token"})
    assert metrics.status_code == 200
    assert metrics.json()["contacts_total"] == 1


def test_validation_error_shape(tmp_path):
    settings = replace(
        Settings.from_env(),
        data_dir=tmp_path,
        logs_dir=tmp_path / "logs",
        request_log_file=tmp_path / "logs" / "requests.log",
        app_log_file=tmp_path / "logs" / "app.log",
        mailbox_dir=tmp_path / "mailbox",
        openai_api_key=None,
    )
    app = create_app(settings)
    client = TestClient(app)

    response = client.post("/api/contact", json={"name": "A"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["request_id"]


def test_rate_limit_returns_429(tmp_path):
    settings = replace(
        Settings.from_env(),
        data_dir=tmp_path,
        logs_dir=tmp_path / "logs",
        request_log_file=tmp_path / "logs" / "requests.log",
        app_log_file=tmp_path / "logs" / "app.log",
        mailbox_dir=tmp_path / "mailbox",
        openai_api_key=None,
        rate_limit_requests=1,
        rate_limit_window_seconds=60,
    )
    app = create_app(settings)
    client = TestClient(app)
    payload = {
        "name": "Nikolay Ivanov",
        "phone": "+79991234567",
        "email": "nikolay@example.com",
        "comment": "Нужно обсудить проект и API-интеграцию.",
    }

    assert client.post("/api/contact", json=payload).status_code == 201
    limited = client.post("/api/contact", json={**payload, "email": "another@example.com"})

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limit_exceeded"
    assert "Retry-After" in limited.headers
