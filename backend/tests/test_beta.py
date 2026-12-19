"""Exercise live job ownership, request limits, and persistence in private beta."""
import io
import os
import time

from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.main import app
from app.services.job_storage import prune_expired_jobs


def test_beta_job_is_durable_and_only_visible_to_its_owner(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "private_beta", True)
    monkeypatch.setattr(settings, "results_dir", tmp_path)
    owner = {"X-SceneNav-User": "alice"}
    other = {"X-SceneNav-User": "bob"}
    sample = settings.base_dir / "frontend/public/data/references/scene_00_reference.png"
    with Image.open(sample) as image:
        image.thumbnail((400, 400))
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
    image_bytes = buffer.getvalue()

    with TestClient(app) as client:
        files = {
            "reference_image": ("reference.png", image_bytes, "image/png"),
            "query_image": ("query.png", image_bytes, "image/png"),
        }
        assert client.post("/api/v1/match", files=files).status_code == 401
        assert client.post("/api/v1/match", files=files, headers={
            **owner, "Origin": "https://another.example",
        }).status_code == 403
        assert client.post("/api/v1/evaluate", headers=owner, json={
            "manifest_name": "synthetic_pairs.json",
        }).status_code == 404
        created = client.post("/api/v1/match", files=files, headers=owner)
        assert created.status_code == 200, created.text
        assert created.json()["status"] == "success"
        job_id = created.json()["job_id"]

    with TestClient(app) as client:
        for url in (
            f"/api/v1/jobs/{job_id}",
            f"/api/v1/artifacts/{job_id}/result.json",
            f"/api/v1/jobs/{job_id}/report.pdf",
        ):
            assert client.get(url).status_code == 401
            assert client.get(url, headers=other).status_code == 404
            response = client.get(url, headers=owner)
            assert response.status_code == 200, response.text
            assert response.headers["cache-control"] == "no-store"
        report = client.get(f"/api/v1/jobs/{job_id}/report.pdf", headers=owner)
        assert report.content.startswith(b"%PDF")
        expired = time.time() - (settings.job_retention_hours + 2) * 3600
        os.utime(tmp_path / job_id / ".owner", (expired, expired))
        assert client.get(f"/api/v1/jobs/{job_id}", headers=owner).status_code == 404
        prune_expired_jobs()
        assert not (tmp_path / job_id).exists()

        monkeypatch.setattr(settings, "matches_per_minute", 1)
        client.post("/api/v1/match", headers={"X-SceneNav-User": "charlie"})
        response = client.post("/api/v1/match", headers={"X-SceneNav-User": "charlie"})
        assert response.status_code == 429
        assert response.headers["retry-after"]
