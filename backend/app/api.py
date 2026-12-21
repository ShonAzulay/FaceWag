"""Participant-facing API.

Session flow enforced by the server (the client cannot skip steps):

    create -> consent -> demographics -> screen -> validation(passed)
           -> trials (with drift checks) -> open answers (optional) -> complete

Withdrawal is allowed at any time and deletes the participant's data. After
the session, the personal code shown to the participant does the same.
"""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import schemas
from .config import Settings
from .design import constrained_order
from .metrics import evaluate_validation, trial_quality
from .models import (
    Calibration, Demographics, Event, OpenAnswers, Participant, Trial, WithdrawalCode, age_range, years_range,
)
from .stimuli import AOI_NAMES, StimulusSet

CONSENT_VERSION = "draft-2026-12"

# No 0/O, 1/I/L: easy to read back and type. 12 characters ~ 59 bits.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

router = APIRouter(prefix="/api")


def new_withdrawal_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(12))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def hash_code(code: str) -> str:
    """Hash of the normalized code (case, dashes and spaces ignored)."""
    return hashlib.sha256(re.sub(r"[^A-Z0-9]", "", code.upper()).encode()).hexdigest()


def _erase(db: Session, p: Participant) -> None:
    """Delete everything about a participant except the bare, anonymous row."""
    for model in (Trial, Calibration, Event, Demographics, OpenAnswers, WithdrawalCode):
        db.execute(delete(model).where(model.participant_id == p.id))
    p.status = "withdrawn"
    p.screen = None
    p.user_agent = None
    p.stimulus_order = []


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request):
    yield from request.app.state.db.session()


def get_stimuli(request: Request) -> StimulusSet:
    return request.app.state.stimuli


def _participant(db: Session, participant_id: str, *, active: bool = True) -> Participant:
    p = db.get(Participant, participant_id)
    if p is None:
        raise HTTPException(404, "unknown participant")
    if active and p.status != "active":
        raise HTTPException(409, f"session is {p.status}")
    return p


def _require(cond: bool, step: str) -> None:
    if not cond:
        raise HTTPException(409, f"step required first: {step}")


def _has_passed_validation(db: Session, p: Participant) -> bool:
    last = db.scalars(
        select(Calibration).where(Calibration.participant_id == p.id).order_by(Calibration.id.desc()).limit(1)
    ).first()
    return bool(last and last.passed)


def _config(settings: Settings, stim: StimulusSet) -> schemas.ExperimentConfig:
    return schemas.ExperimentConfig(
        fixation_ms=settings.fixation_ms,
        stimulus_ms=settings.stimulus_ms,
        break_every=settings.break_every,
        drift_check_every=settings.drift_check_every,
        validation_threshold_deg=settings.validation_threshold_deg,
        max_recalibrations=settings.max_recalibrations,
        n_trials=len(stim.stimuli),
        aois=list(AOI_NAMES),
        consent_version=CONSENT_VERSION,
        placeholder_stimuli=stim.placeholder,
        practice_images=[f"/stimuli/practice/{name}" for name in stim.practice_files],
    )


@router.get("/health")
def health(stim: StimulusSet = Depends(get_stimuli)):
    return {"status": "ok", "stimulus_set": stim.version, "n_stimuli": len(stim.stimuli)}


@router.post("/sessions", response_model=schemas.SessionCreated, status_code=201)
def create_session(
    body: schemas.SessionCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    stim: StimulusSet = Depends(get_stimuli),
):
    seed = secrets.randbelow(2**31)
    order, ok = constrained_order(stim.stimuli, seed)
    p = Participant(
        lang=body.lang,
        recruitment_group=body.recruitment_group,
        recruitment_source=body.recruitment_source or None,
        user_agent=body.user_agent,
        screen=body.screen.model_dump(),
        gaze_provider=body.gaze_provider,
        seed=seed,
        stimulus_order=order,
        viewing_distance_cm=settings.default_viewing_distance_cm,
    )
    db.add(p)
    db.flush()
    if not ok:
        db.add(Event(participant_id=p.id, type="order_constraints_relaxed"))
    code = new_withdrawal_code()
    db.add(WithdrawalCode(code_hash=hash_code(code), participant_id=p.id))
    db.commit()
    return schemas.SessionCreated(participant_id=p.id, withdrawal_code=code, config=_config(settings, stim))


@router.post("/sessions/{pid}/lang", status_code=204)
def set_lang(pid: str, body: schemas.LangIn, db: Session = Depends(get_db)):
    p = _participant(db, pid)
    p.lang = body.lang
    db.commit()


@router.post("/sessions/{pid}/consent", status_code=204)
def consent(pid: str, body: schemas.ConsentIn, db: Session = Depends(get_db)):
    p = _participant(db, pid)
    if body.consent_version != CONSENT_VERSION:
        raise HTTPException(409, "consent form version changed; reload the page")
    p.consent_at = datetime.now(timezone.utc)
    p.consent_version = body.consent_version
    db.commit()


def classify_group(d: schemas.DemographicsIn, settings: Settings) -> str:
    if d.profession == "none":
        return "lay"
    if d.profession in ("veterinarian", "trainer") and d.years_experience >= settings.min_professional_years:
        return "professional"
    return "ineligible"


@router.post("/sessions/{pid}/demographics", response_model=schemas.DemographicsOut)
def demographics(
    pid: str,
    body: schemas.DemographicsIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    p = _participant(db, pid)
    _require(p.consent_at is not None, "consent")
    # The exact age and years are used here and then dropped; only ranges are stored.
    group = classify_group(body, settings)
    row = db.get(Demographics, pid) or Demographics(participant_id=pid)
    row.age_range = age_range(body.age)
    row.years_range = years_range(body.years_experience)
    row.gender = body.gender
    row.dog_owner = body.dog_owner
    row.profession = body.profession
    row.vision_corrected = body.vision_corrected
    row.country = body.country
    row.labrador_owner = body.labrador_owner
    row.body_language_familiarity = body.body_language_familiarity
    row.group = group
    db.add(row)
    db.commit()
    return schemas.DemographicsOut(group=group)


@router.post("/sessions/{pid}/screen", status_code=204)
def screen(pid: str, body: schemas.ScreenCalibrationIn, db: Session = Depends(get_db)):
    p = _participant(db, pid)
    _require(p.consent_at is not None, "consent")
    p.px_per_cm = body.px_per_cm
    if body.viewing_distance_cm:
        p.viewing_distance_cm = body.viewing_distance_cm
    if body.screen:
        p.screen = body.screen.model_dump()
    db.commit()


@router.post("/sessions/{pid}/validations", response_model=schemas.ValidationOut)
def validation(
    pid: str,
    body: schemas.ValidationIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    p = _participant(db, pid)
    _require(p.demographics is not None, "demographics")
    _require(p.px_per_cm is not None, "screen")

    result = evaluate_validation(
        [(pt.target_x, pt.target_y, pt.samples) for pt in body.points],
        p.px_per_cm,
        p.viewing_distance_cm or settings.default_viewing_distance_cm,
        settings.validation_threshold_deg,
        settings.min_sampling_hz,
    )

    def finite(x: float) -> float | None:
        return x if x != float("inf") else None

    db.add(
        Calibration(
            participant_id=pid,
            kind=body.kind,
            after_trial=body.after_trial,
            # -1 marks "no usable samples" (JSON/SQL cannot hold infinity).
            accuracy_px=-1 if finite(result.accuracy_px) is None else result.accuracy_px,
            precision_px=-1 if finite(result.precision_px) is None else result.precision_px,
            accuracy_deg=finite(result.accuracy_deg),
            precision_deg=finite(result.precision_deg),
            sampling_hz=result.sampling_hz,
            passed=result.passed,
            points=[
                {
                    "target": [q.target_x, q.target_y],
                    "n": q.n_samples,
                    "mean": [q.mean_x, q.mean_y],
                    "accuracy_px": q.accuracy_px,
                    "precision_px": q.precision_px,
                    "samples": pt.samples,
                }
                for q, pt in zip(result.points, body.points)
            ],
        )
    )

    if result.passed:
        action = "continue"
    elif p.recalibrations_used < settings.max_recalibrations:
        p.recalibrations_used += 1
        action = "recalibrate"
    else:
        p.status = "excluded"
        p.exclusion_reason = "validation_failed" if body.kind != "drift" else "drift_failed"
        action = "exclude"
    db.commit()
    return schemas.ValidationOut(
        passed=result.passed,
        accuracy_deg=finite(result.accuracy_deg),
        precision_deg=finite(result.precision_deg),
        accuracy_px=finite(result.accuracy_px),
        sampling_hz=result.sampling_hz,
        action=action,
        recalibrations_left=settings.max_recalibrations - p.recalibrations_used,
    )


@router.get("/sessions/{pid}/stimuli", response_model=list[schemas.StimulusOut])
def stimuli_for(pid: str, db: Session = Depends(get_db), stim: StimulusSet = Depends(get_stimuli)):
    """Ordered image list for this participant. Contains no labels."""
    p = _participant(db, pid)
    _require(p.consent_at is not None, "consent")
    by_id = stim.by_id()
    return [
        schemas.StimulusOut(trial_index=i, stimulus_id=sid, url=f"/stimuli/{by_id[sid].file}")
        for i, sid in enumerate(p.stimulus_order)
    ]


@router.post("/sessions/{pid}/trials", response_model=schemas.TrialOut)
def trial(
    pid: str,
    body: schemas.TrialIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    p = _participant(db, pid)
    _require(p.demographics is not None, "demographics")
    _require(_has_passed_validation(db, p), "validation")
    if body.trial_index >= len(p.stimulus_order) or p.stimulus_order[body.trial_index] != body.stimulus_id:
        raise HTTPException(422, "stimulus does not match this participant's order")

    q = trial_quality(body.gaze, body.image_rect, body.stimulus_duration_ms, settings.min_sampling_hz, body.client_flags)
    existing = db.scalars(
        select(Trial).where(Trial.participant_id == pid, Trial.trial_index == body.trial_index)
    ).first()
    if existing is None:  # retries after a network error are idempotent
        db.add(
            Trial(
                participant_id=pid,
                trial_index=body.trial_index,
                stimulus_id=body.stimulus_id,
                lang=body.lang,
                response=body.response,
                confidence=body.confidence,
                self_report_aois=body.self_report_aois,
                rt_ms=body.rt_ms,
                stimulus_duration_ms=body.stimulus_duration_ms,
                image_rect=body.image_rect,
                viewport=body.viewport,
                gaze=[list(s) for s in body.gaze],
                n_samples=q.n_samples,
                sampling_hz=q.sampling_hz,
                gaze_on_image_ratio=q.on_image_ratio,
                quality_flags=q.flags,
            )
        )
        db.commit()

    every = settings.drift_check_every
    n_done = body.trial_index + 1
    due = bool(every) and n_done % every == 0 and n_done < len(p.stimulus_order)
    return schemas.TrialOut(
        trial_index=body.trial_index,
        n_samples=q.n_samples,
        sampling_hz=q.sampling_hz,
        quality_flags=q.flags,
        drift_check_due=due,
    )


@router.post("/sessions/{pid}/events", status_code=204)
def event(pid: str, body: schemas.EventIn, db: Session = Depends(get_db)):
    p = _participant(db, pid, active=False)
    if p.status == "withdrawn":
        return
    n = db.scalar(select(func.count()).select_from(Event).where(Event.participant_id == pid))
    if n >= 1000:  # cap per-session event volume
        return
    db.add(Event(participant_id=pid, type=body.type, trial_index=body.trial_index, data=body.data))
    db.commit()


def _all_trials_done(db: Session, p: Participant) -> bool:
    n = db.scalar(select(func.count()).select_from(Trial).where(Trial.participant_id == p.id))
    return n == len(p.stimulus_order)


@router.post("/sessions/{pid}/open-answers", status_code=204)
def open_answers(pid: str, body: schemas.OpenAnswersIn, db: Session = Depends(get_db)):
    """Open questions after the last trial. Sending again replaces the answers."""
    p = _participant(db, pid)
    _require(_all_trials_done(db, p), "all trials")
    row = db.get(OpenAnswers, pid) or OpenAnswers(participant_id=pid)
    row.positive_signs = body.positive_signs
    row.negative_signs = body.negative_signs
    db.add(row)
    db.commit()


@router.post("/sessions/{pid}/complete", status_code=204)
def complete(pid: str, db: Session = Depends(get_db)):
    p = _participant(db, pid)
    _require(_all_trials_done(db, p), "all trials")
    p.status = "completed"
    p.completed_at = datetime.now(timezone.utc)
    db.commit()


@router.post("/sessions/{pid}/withdraw", status_code=204)
def withdraw(pid: str, db: Session = Depends(get_db)):
    """Participant withdraws consent: delete everything except the bare row."""
    _erase(db, _participant(db, pid, active=False))
    db.commit()


@router.post("/withdraw-by-code", status_code=204)
def withdraw_by_code(body: schemas.WithdrawByCodeIn, db: Session = Depends(get_db)):
    """Withdrawal after the session, with the personal code from the end screen."""
    row = db.get(WithdrawalCode, hash_code(body.code))
    if row is None:
        raise HTTPException(404, "unknown code")
    _erase(db, db.get(Participant, row.participant_id))
    db.commit()
