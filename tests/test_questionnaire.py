"""Meeting questionnaire: two background questions (Labrador ownership and
familiarity with dog body language), two practice images before the trials, and
two open questions after the last trial."""
import csv
import io
import shutil

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from backend.app.config import ROOT_DIR, Settings
from backend.app.main import create_app
from tests.conftest import (
    DEMO_LAY, PX_PER_CM, SCREEN, ready_session, start_session, trial_body, validation_points,
)

AUTH = {"Authorization": "Bearer test-token"}


def export(client, table):
    text_ = client.get(f"/api/admin/export/{table}.csv", headers=AUTH).text.lstrip("\ufeff")
    return list(csv.DictReader(io.StringIO(text_)))


def consented(client):
    pid, cfg = start_session(client)
    client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]})
    return pid


def test_new_background_questions_are_required(client):
    pid = consented(client)
    for missing in ("labrador_owner", "body_language_familiarity"):
        body = {k: v for k, v in DEMO_LAY.items() if k != missing}
        assert client.post(f"/api/sessions/{pid}/demographics", json=body).status_code == 422, missing


def test_new_background_answers_are_validated(client):
    pid = consented(client)
    for bad in ({"labrador_owner": "maybe"}, {"body_language_familiarity": 0},
                {"body_language_familiarity": 6}):
        assert client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY | bad).status_code == 422, bad


def test_new_background_answers_are_exported(client):
    pid, _ = ready_session(client, DEMO_LAY | {"labrador_owner": "yes", "body_language_familiarity": 2})
    row = next(r for r in export(client, "demographics") if r["participant_id"] == pid)
    assert (row["labrador_owner"], row["body_language_familiarity"]) == ("yes", "2")


def test_new_background_answers_do_not_change_the_group(client):
    for labrador in ("yes", "no"):
        for familiarity in (1, 5):
            pid = consented(client)
            body = DEMO_LAY | {"labrador_owner": labrador, "body_language_familiarity": familiarity}
            assert client.post(f"/api/sessions/{pid}/demographics", json=body).json()["group"] == "lay"
            body |= {"profession": "trainer", "years_experience": 2}
            assert client.post(f"/api/sessions/{pid}/demographics", json=body).json()["group"] == "ineligible"


def test_database_without_the_new_columns_keeps_working(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    settings = Settings(database_url=url, admin_token="test-token", stimuli_dir=ROOT_DIR / "stimuli")
    old_pid, _ = ready_session(TestClient(create_app(settings)))
    engine = create_engine(url)
    with engine.begin() as db:  # back to the tables from before the questionnaire
        for column in ("labrador_owner", "body_language_familiarity"):
            db.execute(text(f"ALTER TABLE demographics DROP COLUMN {column}"))
        db.execute(text("DROP TABLE open_answers"))
    engine.dispose()

    client = TestClient(create_app(settings))
    found = inspect(create_engine(url))
    assert {"labrador_owner", "body_language_familiarity"} <= {c["name"] for c in found.get_columns("demographics")}
    assert found.has_table("open_answers")
    new_pid, _ = ready_session(client)
    rows = {r["participant_id"]: r for r in export(client, "demographics")}
    assert rows[old_pid]["group"] == "lay" and rows[old_pid]["labrador_owner"] == ""
    assert rows[new_pid]["labrador_owner"] == DEMO_LAY["labrador_owner"]


# ---------------------------------------------------------------- open questions after the last trial


def finish_trials(client, pid):
    for it in client.get(f"/api/sessions/{pid}/stimuli").json():
        assert client.post(f"/api/sessions/{pid}/trials", json=trial_body(it["trial_index"], it["stimulus_id"])).status_code == 200


def open_answers(client, pid, **body):
    return client.post(f"/api/sessions/{pid}/open-answers", json=body)


def test_open_answers_only_after_the_last_trial(client):
    pid, _ = ready_session(client)
    assert open_answers(client, pid, positive_signs="x").status_code == 409
    finish_trials(client, pid)
    assert open_answers(client, pid, positive_signs="Soft eyes", negative_signs="Ears back").status_code == 204
    assert client.post(f"/api/sessions/{pid}/complete").status_code == 204
    rows = export(client, "open_answers")
    assert [(r["participant_id"], r["positive_signs"], r["negative_signs"]) for r in rows] == [
        (pid, "Soft eyes", "Ears back")]


def test_open_answers_may_be_empty(client):
    pid, _ = ready_session(client)
    finish_trials(client, pid)
    assert open_answers(client, pid).status_code == 204
    assert open_answers(client, pid, positive_signs="  ", negative_signs="").status_code == 204
    row = export(client, "open_answers")[0]
    assert (row["positive_signs"], row["negative_signs"]) == ("", "")


def test_open_answers_are_limited_to_1000_characters(client):
    pid, _ = ready_session(client)
    finish_trials(client, pid)
    assert open_answers(client, pid, positive_signs="א" * 1001).status_code == 422
    assert open_answers(client, pid, negative_signs="a" * 1001).status_code == 422
    assert open_answers(client, pid, positive_signs="א" * 1000, negative_signs="a" * 1000).status_code == 204


def test_open_answers_can_be_changed_before_completion(client):
    pid, _ = ready_session(client)
    finish_trials(client, pid)
    open_answers(client, pid, positive_signs="first")
    open_answers(client, pid, positive_signs="second")
    assert [r["positive_signs"] for r in export(client, "open_answers")] == ["second"]
    client.post(f"/api/sessions/{pid}/complete")
    assert open_answers(client, pid, positive_signs="third").status_code == 409


def test_open_answers_keep_hebrew_and_line_breaks(client):
    pid, _ = ready_session(client)
    finish_trials(client, pid)
    open_answers(client, pid, positive_signs="זנב מכשכש,\nאוזניים רפויות")
    assert export(client, "open_answers")[0]["positive_signs"] == "זנב מכשכש,\nאוזניים רפויות"


def test_open_answers_cannot_become_spreadsheet_formulas(client):
    pid, _ = ready_session(client)
    finish_trials(client, pid)
    open_answers(client, pid, positive_signs="=HYPERLINK(\"x\")", negative_signs="- ears back")
    row = export(client, "open_answers")[0]
    assert (row["positive_signs"], row["negative_signs"]) == ("'=HYPERLINK(\"x\")", "'- ears back")


def test_withdrawing_deletes_open_answers(client):
    pid, _ = ready_session(client)
    finish_trials(client, pid)
    open_answers(client, pid, positive_signs="secret")
    assert len(export(client, "open_answers")) == 1
    assert client.post(f"/api/sessions/{pid}/withdraw").status_code == 204
    assert export(client, "open_answers") == []
    assert pid not in client.get("/api/admin/export/demographics.csv", headers=AUTH).text


def test_withdrawing_by_code_deletes_open_answers(client):
    r = client.post("/api/sessions", json={"lang": "he", "screen": SCREEN})
    pid, code, cfg = r.json()["participant_id"], r.json()["withdrawal_code"], r.json()["config"]
    client.post(f"/api/sessions/{pid}/consent", json={"agreed": True, "consent_version": cfg["consent_version"]})
    client.post(f"/api/sessions/{pid}/demographics", json=DEMO_LAY)
    client.post(f"/api/sessions/{pid}/screen", json={"px_per_cm": PX_PER_CM})
    client.post(f"/api/sessions/{pid}/validations", json={"kind": "initial", "points": validation_points()})
    finish_trials(client, pid)
    open_answers(client, pid, negative_signs="secret")
    client.post(f"/api/sessions/{pid}/complete")
    assert len(export(client, "open_answers")) == 1
    assert client.post("/api/withdraw-by-code", json={"code": code}).status_code == 204
    assert export(client, "open_answers") == []


# ---------------------------------------------------------------- practice images

def test_practice_images_are_listed_and_served(client):
    _, cfg = start_session(client)
    assert cfg["practice_images"] == ["/stimuli/practice/practice1.svg", "/stimuli/practice/practice2.svg"]
    for url in cfg["practice_images"]:
        assert client.get(url).status_code == 200


def test_practice_images_are_not_experiment_images(client):
    _, cfg = start_session(client)
    experiment = {p.read_bytes() for p in (ROOT_DIR / "stimuli" / "images").iterdir()}
    for url in cfg["practice_images"]:
        assert client.get(url).content not in experiment


def test_server_refuses_a_practice_image_from_the_experiment_set(tmp_path):
    stim = tmp_path / "stimuli"
    shutil.copytree(ROOT_DIR / "stimuli", stim)
    shutil.copy(stim / "images" / "demo03.jpg", stim / "practice" / "practice3.jpg")
    with pytest.raises(ValueError, match="practice3.jpg"):
        create_app(Settings(database_url=f"sqlite:///{tmp_path / 'x.db'}", stimuli_dir=stim))
