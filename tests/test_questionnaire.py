"""Background questions added for the meeting questionnaire: Labrador ownership
and familiarity with dog body language."""
import csv
import io

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from backend.app.config import ROOT_DIR, Settings
from backend.app.main import create_app
from tests.conftest import DEMO_LAY, ready_session, start_session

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
    with engine.begin() as db:  # back to the demographics table from before these questions
        for column in ("labrador_owner", "body_language_familiarity"):
            db.execute(text(f"ALTER TABLE demographics DROP COLUMN {column}"))
    engine.dispose()

    client = TestClient(create_app(settings))
    cols = {c["name"] for c in inspect(create_engine(url)).get_columns("demographics")}
    assert {"labrador_owner", "body_language_familiarity"} <= cols
    new_pid, _ = ready_session(client)
    rows = {r["participant_id"]: r for r in export(client, "demographics")}
    assert rows[old_pid]["group"] == "lay" and rows[old_pid]["labrador_owner"] == ""
    assert rows[new_pid]["labrador_owner"] == DEMO_LAY["labrador_owner"]
