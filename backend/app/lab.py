"""Admin Lab: measures webcam gaze accuracy, apart from the experiment.

The page is /admin. Every request needs FACEWAG_ADMIN_TOKEN. Runs go to
lab_runs / lab_points and never touch participant tables. The browser sends
raw gaze samples; all scoring is done here.
"""
from __future__ import annotations

import math
from dataclasses import asdict
from itertools import groupby
from statistics import fmean
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api import get_db, get_settings
from .config import Settings
from .export import require_admin
from .metrics import (
    evaluate_validation, lab_point, lab_summary, px_per_cm_from_diagonal, sampling_rate_hz, stability,
)
from .models import LabPoint, LabRun
from .schemas import Finite, SampleT, ValidationPointIn

# A device's average is called stable when its 95% confidence interval is at
# most this wide on each side.
STABLE_WITHIN_DEG = 0.5

router = APIRouter(prefix="/api/admin/lab", dependencies=[Depends(require_admin)])

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class LabPointIn(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    target_x: Finite
    target_y: Finite
    width: Finite = Field(gt=0)
    height: Finite = Field(gt=0)
    # Time is relative to the key press: negative = before it.
    samples: list[SampleT] = Field(max_length=20000)


class LabRunIn(BaseModel):
    device: Name
    screen_inches: Finite = Field(ge=5, le=100)
    distance_cm: Finite = Field(ge=25, le=150)
    lighting: Literal["day", "night", "lamp"]
    browser: Name
    viewport_width: Finite = Field(ge=200, le=20000)
    viewport_height: Finite = Field(ge=200, le=20000)
    device_pixel_ratio: Finite = Field(gt=0, le=10)
    card_px_per_cm: Finite | None = Field(default=None, ge=10, le=400)
    gaze_provider: Literal["webgazer", "mouse"]
    calibration_points: int = Field(ge=1, le=100)
    grid_cols: int = Field(ge=2, le=12)
    grid_rows: int = Field(ge=2, le=12)
    window_ms: Finite = Field(ge=100, le=3000)
    validation: list[ValidationPointIn] = Field(max_length=25)
    points: list[LabPointIn] = Field(max_length=144)

    @model_validator(mode="after")
    def _covers_grid(self) -> LabRunIn:
        cells = {(r, c) for r in range(self.grid_rows) for c in range(self.grid_cols)}
        if len(self.points) != len(cells) or {(p.row, p.col) for p in self.points} != cells:
            raise ValueError("points must cover every grid cell exactly once")
        return self


def _columns(row: LabRun | LabPoint, skip: tuple[str, ...] = ()) -> dict:
    return {c.key: getattr(row, c.key) for c in row.__table__.columns if c.key not in skip}


def _detail(run: LabRun) -> dict:
    return _columns(run) | {"points": [_columns(p, skip=("samples",)) for p in run.points]}


@router.post("/runs", status_code=201)
def create_run(body: LabRunIn, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    density = body.card_px_per_cm or px_per_cm_from_diagonal(
        body.viewport_width, body.viewport_height, body.screen_inches
    )
    scored = [
        lab_point((p.target_x, p.target_y), (p.width, p.height), p.samples, body.window_ms, density, body.distance_cm)
        for p in body.points
    ]
    check = evaluate_validation(
        [(p.target_x, p.target_y, p.samples) for p in body.validation],
        density, body.distance_cm, settings.validation_threshold_deg, settings.min_sampling_hz,
    )
    run = LabRun(
        **body.model_dump(exclude={"points", "validation", "card_px_per_cm"}),
        resolution_width=round(body.viewport_width * body.device_pixel_ratio),
        resolution_height=round(body.viewport_height * body.device_pixel_ratio),
        px_per_cm=density,
        px_per_cm_source="card" if body.card_px_per_cm else "screen_size",
        validation_deg=check.accuracy_deg if math.isfinite(check.accuracy_deg) else None,
        sampling_hz=fmean(sampling_rate_hz(p.samples) for p in body.points),
        **asdict(lab_summary(scored, density)),
    )
    for i, (p, s) in enumerate(zip(body.points, scored)):
        result = asdict(s)
        del result["sample_distances_px"]
        run.points.append(LabPoint(order_index=i, **p.model_dump(), **result))
    db.add(run)
    db.commit()
    db.refresh(run)
    return _detail(run)


@router.get("/runs/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.get(LabRun, run_id)
    if run is None:
        raise HTTPException(404, "unknown run")
    return _detail(run)


def _device_stats(runs: list[LabRun]) -> list[dict]:
    """One row per device and screen size. Mouse runs and runs with no gaze are left out."""

    def key(r: LabRun):
        return r.device, r.screen_inches

    usable = sorted((r for r in runs if r.gaze_provider != "mouse" and r.n_valid), key=key)
    out = []
    for (device, inches), group in groupby(usable, key=key):
        rows = list(group)
        s = stability([r.mean_error_deg for r in rows], STABLE_WITHIN_DEG)
        out.append({
            "device": device,
            "screen_inches": inches,
            "n_runs": s.n,
            "mean_error_deg": s.mean,
            "ci_half_width_deg": s.half_width,
            "stable": s.stable,
            "runs_needed": s.runs_needed,
            "mean_error_cm": fmean(r.mean_error_cm for r in rows),
            "hit_rate": fmean(r.hit_rate for r in rows),
            "aoi85_cm": fmean(r.aoi85_cm for r in rows),
        })
    return out


@router.get("/runs")
def list_runs(db: Session = Depends(get_db)):
    runs = list(db.scalars(select(LabRun).order_by(LabRun.id.desc())))
    return {"runs": [_columns(r) for r in runs], "devices": _device_stats(runs), "stable_within_deg": STABLE_WITHIN_DEG}
