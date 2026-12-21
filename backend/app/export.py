"""Researcher data export (CSV). Protected by FACEWAG_ADMIN_TOKEN.

Tables:
    participants   one row per session
    demographics   one row per participant
    validations    one row per validation / drift check (no raw samples)
    trials         one row per trial, joined with ground truth and model output
    gaze           long format, one row per gaze sample, with image-normalized
                   coordinates and the AOI the sample falls in
    events         session events (fullscreen exits, tab switches, ...)
    open_answers   free-text answers after the last trial, one row per participant
    lab_runs       one row per accuracy test from /admin (not participant data);
                   corrected_* columns: the same scores after the bias correction
    lab_points     one row per key press in those tests (no raw samples)
"""
from __future__ import annotations

import csv
import io
import secrets
from collections.abc import Iterable, Iterator

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api import get_db, get_settings, get_stimuli
from .config import Settings
from .models import Calibration, Demographics, Event, LabPoint, LabRun, OpenAnswers, Participant, Trial
from .stimuli import AOI_NAMES, StimulusSet, aoi_of

router = APIRouter(prefix="/api/admin")


def require_admin(authorization: str | None = Header(default=None), settings: Settings = Depends(get_settings)):
    if not settings.admin_token:
        raise HTTPException(403, "export disabled: set FACEWAG_ADMIN_TOKEN")
    expected = f"Bearer {settings.admin_token}"
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(401, "invalid admin token")


def _csv(header: list[str], rows: Iterable[list]) -> Iterator[str]:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    yield "﻿" + buf.getvalue()  # BOM so Excel opens UTF-8 correctly
    for row in rows:
        buf.seek(0)
        buf.truncate()
        writer.writerow(row)
        yield buf.getvalue()


def _iso(dt) -> str:
    return dt.isoformat() if dt else ""


def participants_rows(db: Session):
    header = [
        "participant_id", "status", "exclusion_reason", "created_at", "completed_at", "lang",
        "recruitment_group", "recruitment_source", "consent_version", "gaze_provider", "px_per_cm",
        "viewing_distance_cm", "screen_width", "screen_height", "window_width", "window_height",
        "device_pixel_ratio", "recalibrations_used", "seed", "stimulus_order", "user_agent",
    ]

    def rows():
        for p in db.scalars(select(Participant).order_by(Participant.created_at)):
            s = p.screen or {}
            yield [
                p.id, p.status, p.exclusion_reason or "", _iso(p.created_at), _iso(p.completed_at), p.lang,
                p.recruitment_group, p.recruitment_source or "", p.consent_version or "", p.gaze_provider or "",
                p.px_per_cm or "", p.viewing_distance_cm or "", s.get("screen_width", ""), s.get("screen_height", ""),
                s.get("window_width", ""), s.get("window_height", ""), s.get("device_pixel_ratio", ""),
                p.recalibrations_used, p.seed, "|".join(p.stimulus_order or []), p.user_agent or "",
            ]

    return header, rows()


def demographics_rows(db: Session):
    header = ["participant_id", "group", "age_range", "gender", "dog_owner", "profession", "years_range",
              "vision_corrected", "country", "labrador_owner", "body_language_familiarity"]

    def rows():
        for d in db.scalars(select(Demographics)):
            yield [d.participant_id, d.group, d.age_range, d.gender, d.dog_owner, d.profession, d.years_range,
                   d.vision_corrected or "", d.country or "", d.labrador_owner or "",
                   d.body_language_familiarity or ""]

    return header, rows()


def validations_rows(db: Session):
    header = ["participant_id", "validation_id", "created_at", "kind", "after_trial", "passed", "accuracy_deg",
              "precision_deg", "accuracy_px", "precision_px", "sampling_hz", "n_points"]

    def rows():
        for c in db.scalars(select(Calibration).order_by(Calibration.id)):
            yield [c.participant_id, c.id, _iso(c.created_at), c.kind,
                   "" if c.after_trial is None else c.after_trial, int(c.passed),
                   "" if c.accuracy_deg is None else round(c.accuracy_deg, 3),
                   "" if c.precision_deg is None else round(c.precision_deg, 3),
                   round(c.accuracy_px, 2), round(c.precision_px, 2), round(c.sampling_hz, 2), len(c.points)]

    return header, rows()


def trials_rows(db: Session, stim: StimulusSet):
    by_id = stim.by_id()
    header = [
        "participant_id", "trial_index", "stimulus_id", "dog_id", "true_state", "model_prediction",
        "model_correct", "response", "human_correct", "outcome_category", "confidence", "self_report_aois",
        "rt_ms", "stimulus_duration_ms", "n_samples", "sampling_hz", "gaze_on_image_ratio", "quality_flags",
        "lang", "image_left", "image_top", "image_width", "image_height",
    ]

    def rows():
        for t in db.scalars(select(Trial).order_by(Trial.participant_id, Trial.trial_index)):
            s = by_id.get(t.stimulus_id)
            human_ok = s is not None and t.response == s.true_state
            if s is None:
                cat = ""
            elif s.model_correct and human_ok:
                cat = "both_correct"
            elif s.model_correct:
                cat = "model_only_correct"
            elif human_ok:
                cat = "human_only_correct"
            else:
                cat = "both_wrong"
            r = t.image_rect
            yield [
                t.participant_id, t.trial_index, t.stimulus_id, s.dog_id if s else "", s.true_state if s else "",
                s.model_prediction if s else "", int(s.model_correct) if s else "", t.response,
                int(human_ok) if s else "", cat, t.confidence, "|".join(t.self_report_aois), round(t.rt_ms, 1),
                round(t.stimulus_duration_ms, 1), t.n_samples, round(t.sampling_hz, 2),
                round(t.gaze_on_image_ratio, 3), "|".join(t.quality_flags), t.lang,
                r["left"], r["top"], r["width"], r["height"],
            ]

    return header, rows()


def gaze_rows(db: Session, stim: StimulusSet):
    by_id = stim.by_id()
    header = ["participant_id", "trial_index", "stimulus_id", "t_ms", "x_px", "y_px", "x_img", "y_img",
              "on_image", "aoi"]

    def rows():
        for t in db.scalars(select(Trial).order_by(Trial.participant_id, Trial.trial_index)):
            r = t.image_rect
            s = by_id.get(t.stimulus_id)
            for ts, x, y in t.gaze:
                xi = (x - r["left"]) / r["width"]
                yi = (y - r["top"]) / r["height"]
                on = 0 <= xi <= 1 and 0 <= yi <= 1
                aoi = (aoi_of(s, xi, yi) if (s and on) else None) or ("face_other" if on else "off_image")
                yield [t.participant_id, t.trial_index, t.stimulus_id, round(ts, 1), round(x, 1), round(y, 1),
                       round(xi, 4), round(yi, 4), int(on), aoi]

    return header, rows()


def events_rows(db: Session):
    header = ["participant_id", "created_at", "type", "trial_index", "data"]

    def rows():
        for e in db.scalars(select(Event).order_by(Event.id)):
            yield [e.participant_id, _iso(e.created_at), e.type, "" if e.trial_index is None else e.trial_index,
                   "" if e.data is None else repr(e.data)]

    return header, rows()


def _text_cell(value: str | None) -> str:
    """Free text as a spreadsheet shows it: a leading =, +, - or @ would make
    Excel read the cell as a formula, so such text gets a leading apostrophe."""
    if not value:
        return ""
    return "'" + value if value[0] in "=+-@" else value


def open_answers_rows(db: Session):
    header = ["participant_id", "created_at", "positive_signs", "negative_signs"]

    def rows():
        for a in db.scalars(select(OpenAnswers).order_by(OpenAnswers.created_at)):
            yield [a.participant_id, _iso(a.created_at), _text_cell(a.positive_signs), _text_cell(a.negative_signs)]

    return header, rows()


def lab_rows(db: Session, model: type[LabRun] | type[LabPoint]):
    header = [c.key for c in model.__table__.columns if c.key not in ("samples", "correction_points")]

    def rows():
        for row in db.scalars(select(model).order_by(model.id)):
            values = [getattr(row, k) for k in header]
            yield ["" if v is None else _iso(v) if k == "created_at" else v for k, v in zip(header, values)]

    return header, rows()


TABLES = ("participants", "demographics", "validations", "trials", "gaze", "events", "open_answers", "lab_runs",
          "lab_points")


@router.get("/export/{table}.csv", dependencies=[Depends(require_admin)])
def export(table: str, db: Session = Depends(get_db), stim: StimulusSet = Depends(get_stimuli)):
    builders = {
        "participants": lambda: participants_rows(db),
        "demographics": lambda: demographics_rows(db),
        "validations": lambda: validations_rows(db),
        "trials": lambda: trials_rows(db, stim),
        "gaze": lambda: gaze_rows(db, stim),
        "events": lambda: events_rows(db),
        "open_answers": lambda: open_answers_rows(db),
        "lab_runs": lambda: lab_rows(db, LabRun),
        "lab_points": lambda: lab_rows(db, LabPoint),
    }
    if table not in builders:
        raise HTTPException(404, f"unknown table; choose from {', '.join(TABLES)}")
    header, rows = builders[table]()
    return StreamingResponse(
        _csv(header, rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="facewag_{table}.csv"'},
    )


@router.get("/summary", dependencies=[Depends(require_admin)])
def summary(db: Session = Depends(get_db)):
    """Recruitment progress per group and status (for monitoring the study)."""
    counts: dict[str, dict[str, int]] = {}
    for p in db.scalars(select(Participant)):
        group = p.demographics.group if p.demographics else "no_demographics"
        counts.setdefault(group, {}).setdefault(p.status, 0)
        counts[group][p.status] += 1
    return {"by_group_and_status": counts, "aois": list(AOI_NAMES)}
