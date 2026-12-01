import csv
import io

from tests.conftest import (
    DEMO_LAY, PX_PER_CM, ready_session, start_session, trial_body, validation_points,
)

AUTH = {"Authorization": "Bearer test-token"}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["n_stimuli"] == 8


def test_security_headers_and_manifest_not_public(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "camera=(self)" in r.headers["permissions-policy"]
    assert "default-src 'self'" in r.headers["content-security-policy"]
    # Ground-truth manifest must never be served.
    assert client.get("/stimuli/stimuli.json").status_code == 404
    assert client.get("/stimuli/images/ph01.svg").status_code == 200


def test_steps_cannot_be_skipped(client):
    pid, cfg = start_session(client)
    assert client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY).status_code == 409
    client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]})
    client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY)
    # validation needs the screen measurement first
    r = client.post(f"/api/sessions/{pid}/validations", json={"kind": "initial", "points": validation_points()})
    assert r.status_code == 409
    client.post(f"/api/sessions/{pid}/screen", json={"px_per_cm": PX_PER_CM})
    stim = client.get(f"/api/sessions/{pid}/stimuli").json()
    # trials need a passed validation
    r = client.post(f"/api/sessions/{pid}/trials", json=trial_body(0, stim[0]["stimulus_id"]))
    assert r.status_code == 409


def test_stale_consent_version_rejected(client):
    pid, _ = start_session(client)
    r = client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": "old"})
    assert r.status_code == 409


def test_stimuli_hide_labels(client):
    pid, _ = ready_session(client)
    items = client.get(f"/api/sessions/{pid}/stimuli").json()
    assert len(items) == 8
    assert set(items[0]) == {"trial_index", "stimulus_id", "url"}


def test_group_classification(client):
    cases = [
        ({"profession": "none"}, "lay"),
        ({"profession": "veterinarian", "years_experience": 5}, "professional"),
        ({"profession": "trainer", "years_experience": 3}, "professional"),
        ({"profession": "trainer", "years_experience": 2}, "ineligible"),
        ({"profession": "other_dog_related", "years_experience": 10}, "ineligible"),
    ]
    for extra, expected in cases:
        pid, cfg = start_session(client)
        client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]})
        r = client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY | extra)
        assert r.json()["group"] == expected, extra


def test_underage_rejected(client):
    pid, cfg = start_session(client)
    client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]})
    assert client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY | {"age": 16}).status_code == 422


def test_failed_validation_recalibrates_then_excludes(client):
    pid, cfg = start_session(client)
    client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]})
    client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY)
    client.post(f"/api/sessions/{pid}/screen", json={"px_per_cm": PX_PER_CM})
    bad = {"kind": "initial", "points": validation_points(offset_px=500)}
    r1 = client.post(f"/api/sessions/{pid}/validations", json=bad).json()
    assert r1["action"] == "recalibrate" and r1["recalibrations_left"] == 0
    r2 = client.post(f"/api/sessions/{pid}/validations", json=bad | {"kind": "recalibration"}).json()
    assert r2["action"] == "exclude"
    # excluded sessions cannot continue
    assert client.get(f"/api/sessions/{pid}/stimuli").status_code == 409


def test_full_session_and_exports(client):
    pid, cfg = ready_session(client)
    items = client.get(f"/api/sessions/{pid}/stimuli").json()
    drift_flags = []
    for it in items:
        r = client.post(f"/api/sessions/{pid}/trials", json=trial_body(it["trial_index"], it["stimulus_id"]))
        assert r.status_code == 200, r.text
        drift_flags.append(r.json()["drift_check_due"])
    # drift_check_every=4 with 8 trials: due after trial 4 only (not after the last)
    assert drift_flags == [False, False, False, True, False, False, False, False]
    assert client.post(f"/api/sessions/{pid}/complete").status_code == 204

    assert client.get("/api/admin/export/trials.csv").status_code == 401
    r = client.get("/api/admin/export/trials.csv", headers=AUTH)
    assert r.status_code == 200
    rows = list(csv.DictReader(io.StringIO(r.text.lstrip("﻿"))))
    assert len(rows) == 8
    assert {row["outcome_category"] for row in rows} <= {
        "both_correct", "model_only_correct", "human_only_correct", "both_wrong"}
    # all responses were "positive": human_correct must equal (true_state == positive)
    assert all(row["human_correct"] == str(int(row["true_state"] == "positive")) for row in rows)

    gaze = list(csv.DictReader(io.StringIO(client.get("/api/admin/export/gaze.csv", headers=AUTH).text.lstrip("﻿"))))
    assert len(gaze) == 8 * 150
    assert {g["aoi"] for g in gaze} <= {"eyes", "ears", "forehead", "nose_mouth", "face_other", "off_image"}

    for table in ("participants", "demographics", "validations", "events"):
        assert client.get(f"/api/admin/export/{table}.csv", headers=AUTH).status_code == 200
    summary = client.get("/api/admin/summary", headers=AUTH).json()
    assert summary["by_group_and_status"]["lay"]["completed"] == 1


def test_trial_must_match_order_and_is_idempotent(client):
    pid, _ = ready_session(client)
    items = client.get(f"/api/sessions/{pid}/stimuli").json()
    wrong = items[1]["stimulus_id"]
    assert client.post(f"/api/sessions/{pid}/trials", json=trial_body(0, wrong)).status_code == 422
    body = trial_body(0, items[0]["stimulus_id"])
    assert client.post(f"/api/sessions/{pid}/trials", json=body).status_code == 200
    assert client.post(f"/api/sessions/{pid}/trials", json=body).status_code == 200
    rows = client.get("/api/admin/export/trials.csv", headers=AUTH).text.strip().splitlines()
    assert len(rows) == 2  # header + one trial
    # cannot complete with trials missing
    assert client.post(f"/api/sessions/{pid}/complete").status_code == 409


def test_invalid_payloads_rejected(client):
    pid, _ = ready_session(client)
    items = client.get(f"/api/sessions/{pid}/stimuli").json()
    body = trial_body(0, items[0]["stimulus_id"])
    for bad in (
        body | {"confidence": 9},
        body | {"self_report_aois": ["tail"]},
        body | {"image_rect": {"left": 0, "top": 0, "width": 0, "height": 10}},
        body | {"response": "happy"},
    ):
        assert client.post(f"/api/sessions/{pid}/trials", json=bad).status_code == 422


def test_withdraw_deletes_data(client):
    pid, _ = ready_session(client)
    items = client.get(f"/api/sessions/{pid}/stimuli").json()
    client.post(f"/api/sessions/{pid}/trials", json=trial_body(0, items[0]["stimulus_id"]))
    client.post(f"/api/sessions/{pid}/events", json={"type": "visibility_hidden"})
    assert client.post(f"/api/sessions/{pid}/withdraw").status_code == 204
    for table in ("trials", "demographics", "validations", "events", "gaze"):
        text = client.get(f"/api/admin/export/{table}.csv", headers=AUTH).text
        assert pid not in text, table
    assert client.get(f"/api/sessions/{pid}/stimuli").status_code == 409


def test_export_disabled_without_token(tmp_path):
    from fastapi.testclient import TestClient

    from backend.app.config import ROOT_DIR, Settings
    from backend.app.main import create_app

    c = TestClient(create_app(Settings(database_url=f"sqlite:///{tmp_path / 'x.db'}", admin_token="",
                                       stimuli_dir=ROOT_DIR / "stimuli")))
    assert c.get("/api/admin/export/trials.csv", headers={"Authorization": "Bearer "}).status_code == 403


def test_debug_and_mouse_sessions_are_marked_in_export(client):
    """Development modes must be easy to exclude from analysis."""
    for provider in ("webgazer_debug", "mouse"):
        start_session(client, gaze_provider=provider)
    assert client.post("/api/sessions", json={"lang": "he", "screen": {
        "screen_width": 1920, "screen_height": 1080, "window_width": 1920,
        "window_height": 1080, "device_pixel_ratio": 1}, "gaze_provider": "other"}).status_code == 422
    text = client.get("/api/admin/export/participants.csv", headers=AUTH).text.lstrip("\ufeff")
    providers = sorted(r["gaze_provider"] for r in csv.DictReader(io.StringIO(text)))
    assert providers == ["mouse", "webgazer_debug"]
