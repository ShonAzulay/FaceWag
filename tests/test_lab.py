from __future__ import annotations

import csv
import io

import pytest
from sqlalchemy import create_engine, inspect, text

from backend.app.config import ROOT_DIR, Settings
from backend.app.main import create_app
from tests.conftest import validation_points

AUTH = {"Authorization": "Bearer test-token"}
RUNS = "/api/admin/lab/runs"


def gaze_at(x: float, y: float, n: int = 15) -> list:
    return [[-i * 33.0, x, y] for i in range(n, 0, -1)]


def run_body(offset_px: float = 0, **overrides) -> dict:
    """2 x 2 grid on a 24" screen at 125% display scaling, gaze shifted right."""
    cell_w, cell_h = 1536 / 2, 864 / 2
    points = []
    for row in range(2):
        for col in range(2):
            x, y = (col + 0.5) * cell_w, (row + 0.5) * cell_h
            points.append({
                "row": row, "col": col, "target_x": x, "target_y": y, "width": 400, "height": 200,
                "samples": gaze_at(x + offset_px, y),
            })
    return {
        "device": "Home PC", "screen_inches": 24, "distance_cm": 60, "lighting": "day", "browser": "Chrome 157",
        "viewport_width": 1536, "viewport_height": 864, "device_pixel_ratio": 1.25, "gaze_provider": "webgazer",
        "calibration_points": 13, "grid_cols": 2, "grid_rows": 2, "window_ms": 500,
        "validation": validation_points(), "points": points,
    } | overrides


def add_run(client, *args, **kwargs) -> dict:
    r = client.post(RUNS, json=run_body(*args, **kwargs), headers=AUTH)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.parametrize("headers, status", [({}, 401), ({"Authorization": "Bearer wrong"}, 401)])
def test_lab_needs_the_admin_token(client, headers, status):
    assert client.get(RUNS, headers=headers).status_code == status
    assert client.get(f"{RUNS}/1", headers=headers).status_code == status
    assert client.post(RUNS, json=run_body(), headers=headers).status_code == status


def test_admin_page_is_served(client):
    r = client.get("/admin")
    assert r.status_code == 200 and "/js/lab.js" in r.text


def test_run_is_scored_with_display_scaling(client):
    run = add_run(client, offset_px=60)
    # 24" 16:9 is 53.13 cm wide and 1536 CSS px, so 60 px is 2.075 cm.
    assert run["px_per_cm"] == pytest.approx(28.91, abs=0.01) and run["px_per_cm_source"] == "screen_size"
    assert (run["resolution_width"], run["resolution_height"]) == (1920, 1080)
    assert run["mean_error_cm"] == run["median_error_cm"] == run["aoi85_cm"] == pytest.approx(2.075, abs=0.001)
    assert run["mean_error_deg"] == pytest.approx(1.98, abs=0.01)
    assert run["hit_rate"] == 1 and run["n_points"] == run["n_valid"] == 4
    assert run["validation_deg"] < 1 and run["sampling_hz"] == pytest.approx(30.3, abs=0.1)


def test_card_measurement_overrides_the_screen_size(client):
    run = add_run(client, offset_px=60, card_px_per_cm=30)
    assert run["px_per_cm"] == 30 and run["px_per_cm_source"] == "card"
    assert run["mean_error_cm"] == pytest.approx(2)


def test_run_is_read_back_with_its_points_in_order(client):
    saved = add_run(client, offset_px=250)
    run = client.get(f"{RUNS}/{saved['id']}", headers=AUTH).json()
    assert run == saved
    assert [(p["row"], p["col"]) for p in run["points"]] == [(0, 0), (0, 1), (1, 0), (1, 1)]
    p = run["points"][0]
    assert p["dx_px"] == 250 and p["dy_px"] == 0 and p["hit"] is False
    assert client.get(f"{RUNS}/999", headers=AUTH).status_code == 404


def test_run_without_any_gaze_is_saved(client):
    body = run_body(validation=[])
    for p in body["points"]:
        p["samples"] = []
    run = client.post(RUNS, json=body, headers=AUTH).json()
    assert run["hit_rate"] == 0 and run["mean_error_deg"] is None and run["validation_deg"] is None
    assert client.get(RUNS, headers=AUTH).json()["devices"] == []


def test_dashboard_groups_by_device_and_screen(client):
    for offset in (50, 60, 70):
        add_run(client, offset_px=offset)
    add_run(client, offset_px=60, screen_inches=14)
    add_run(client, offset_px=500, gaze_provider="mouse")
    data = client.get(RUNS, headers=AUTH).json()
    assert len(data["runs"]) == 5 and data["runs"][0]["gaze_provider"] == "mouse"  # newest first
    assert "points" not in data["runs"][0]
    home = {d["screen_inches"]: d for d in data["devices"]}
    assert set(home) == {14, 24}
    assert home[24]["n_runs"] == 3  # the mouse run is not counted
    assert home[24]["mean_error_deg"] == pytest.approx(1.98, abs=0.01)
    assert 0 < home[24]["ci_half_width_deg"] and home[24]["hit_rate"] == 1
    assert home[14]["n_runs"] == 1 and home[14]["ci_half_width_deg"] is None and home[14]["runs_needed"] == 2


@pytest.mark.parametrize("change", [
    {"device": "  "}, {"screen_inches": 0}, {"lighting": "disco"}, {"distance_cm": 5}, {"window_ms": 0},
    {"grid_cols": 3},  # points do not cover the grid
])
def test_invalid_run_rejected(client, change):
    assert client.post(RUNS, json=run_body(**change), headers=AUTH).status_code == 422


def test_lab_is_separate_from_experiment_data(client):
    add_run(client)
    assert client.get("/api/admin/summary", headers=AUTH).json()["by_group_and_status"] == {}
    for table in ("participants", "validations", "trials", "gaze"):
        rows = client.get(f"/api/admin/export/{table}.csv", headers=AUTH).text.strip().splitlines()
        assert len(rows) == 1, table


def test_existing_database_gets_the_lab_tables(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    create_app(Settings(database_url=url, stimuli_dir=ROOT_DIR / "stimuli"))
    engine = create_engine(url)
    with engine.begin() as db:  # a database from before the lab existed
        db.execute(text("DROP TABLE lab_points"))
        db.execute(text("DROP TABLE lab_runs"))
    create_app(Settings(database_url=url, stimuli_dir=ROOT_DIR / "stimuli"))
    assert {"lab_runs", "lab_points"} <= set(inspect(engine).get_table_names())


def test_lab_csv_export(client):
    add_run(client, offset_px=60, device="מחשב בבית")

    def rows(table):
        r = client.get(f"/api/admin/export/{table}.csv", headers=AUTH)
        assert r.status_code == 200
        return list(csv.DictReader(io.StringIO(r.text.lstrip("﻿"))))

    runs, points = rows("lab_runs"), rows("lab_points")
    assert len(runs) == 1 and len(points) == 4
    assert runs[0]["device"] == "מחשב בבית" and runs[0]["hit_rate"] == "1.0"
    assert points[0]["run_id"] == runs[0]["id"] and float(points[0]["error_cm"]) == pytest.approx(2.075, abs=0.001)
    assert "samples" not in points[0]


def test_samples_after_the_press_are_ignored(client):
    body = run_body()
    for p in body["points"]:
        p["samples"] += [[10 * i, 0, 0] for i in range(1, 30)]
    assert client.post(RUNS, json=body, headers=AUTH).json()["mean_error_cm"] == 0
