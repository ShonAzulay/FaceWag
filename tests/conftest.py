from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.config import ROOT_DIR, Settings
from backend.app.main import create_app

SCREEN = {
    "screen_width": 1920,
    "screen_height": 1080,
    "window_width": 1920,
    "window_height": 1080,
    "device_pixel_ratio": 1,
}
PX_PER_CM = 40.0  # ~ a 22" 1080p monitor


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        admin_token="test-token",
        stimuli_dir=ROOT_DIR / "stimuli",
        drift_check_every=4,
        max_recalibrations=1,
    )


@pytest.fixture
def client(settings) -> TestClient:
    return TestClient(create_app(settings))


def samples_at(x: float, y: float, n: int = 20, jitter: float = 5.0, hz: float = 30.0):
    """Synthetic gaze samples around (x, y)."""
    out = []
    for i in range(n):
        dx = jitter if i % 2 else -jitter
        out.append([500 + i * 1000 / hz, x + dx, y - dx])
    return out


def validation_points(offset_px: float = 0.0, n_points: int = 5):
    targets = [(960, 540), (480, 270), (1440, 270), (480, 810), (1440, 810)][:n_points]
    return [
        {"target_x": x, "target_y": y, "samples": samples_at(x + offset_px, y)}
        for x, y in targets
    ]


def start_session(client: TestClient, **overrides) -> tuple[str, dict]:
    body = {"lang": "he", "screen": SCREEN, "recruitment_group": "lay"} | overrides
    r = client.post("/api/sessions", json=body)
    assert r.status_code == 201, r.text
    data = r.json()
    return data["participant_id"], data["config"]


DEMO_LAY = {"age": 30, "gender": "female", "dog_owner": "never", "profession": "none", "vision_corrected": "none",
            "labrador_owner": "no", "body_language_familiarity": 3}


def ready_session(client: TestClient, demographics: dict | None = None) -> tuple[str, dict]:
    """Session that has passed consent, demographics, screen and validation."""
    pid, cfg = start_session(client)
    assert client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]}).status_code == 204
    assert client.post(f"/api/sessions/{pid}/demographics", json=demographics or DEMO_LAY).status_code == 200
    assert client.post(f"/api/sessions/{pid}/screen", json={"px_per_cm": PX_PER_CM}).status_code == 204
    r = client.post(f"/api/sessions/{pid}/validations", json={"kind": "initial", "points": validation_points()})
    assert r.json()["passed"], r.text
    return pid, cfg


def trial_body(index: int, stimulus_id: str, response: str = "positive") -> dict:
    rect = {"left": 560, "top": 140, "width": 800, "height": 800}
    gaze = [[i * 33.3, 960 + (i % 5) * 10, 400 + (i % 7) * 10] for i in range(150)]
    return {
        "trial_index": index,
        "stimulus_id": stimulus_id,
        "lang": "he",
        "response": response,
        "confidence": 4,
        "self_report_aois": ["eyes", "ears"],
        "rt_ms": 1234.5,
        "stimulus_duration_ms": 5000,
        "image_rect": rect,
        "viewport": {"width": 1920, "height": 1080},
        "gaze": gaze,
        "client_flags": [],
    }
