from fastapi.testclient import TestClient

from app.main import app


def test_boots_autonomously_and_exposes_live_surface() -> None:
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        runs = client.get("/api/v1/runs").json()
        assert runs
        run_id = runs[0]["id"]
        assert len(client.get("/api/v1/companies").json()) == 8
        assert len(client.get(f"/api/v1/runs/{run_id}/agents").json()) >= 10
        assert client.get(f"/api/v1/runs/{run_id}/events?after_id=0").status_code == 200
        assert client.get("/").status_code == 200
        assert client.get("/static/app.js").status_code == 200


def test_exports_are_available() -> None:
    with TestClient(app) as client:
        run_id = client.get("/api/v1/runs").json()[0]["id"]
        for fmt, content_type in (("csv", "text/csv"), ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"), ("pdf", "application/pdf")):
            response = client.get(f"/api/v1/reports/{run_id}/export?format={fmt}")
            assert response.status_code == 200
            assert response.headers["content-type"].startswith(content_type)
