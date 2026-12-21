"""Database tables.

Privacy: no table stores names, e-mails, IP addresses or video. A participant
is identified only by a random UUID generated on the server. Age and years of
experience are stored only as ranges, and the personal withdrawal code only
as a hash.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return uuid.uuid4().hex


# Exact age and years of experience could identify people in a small
# professional pool, so only these ranges are stored.
def age_range(age: int) -> str:
    for top, label in ((24, "18-24"), (34, "25-34"), (44, "35-44"), (54, "45-54"), (64, "55-64")):
        if age <= top:
            return label
    return "65+"


def years_range(years: float) -> str:
    """Ranges are half-open ("3-5" means 3 <= years < 6); 3 is the professional threshold."""
    if years <= 0:
        return "none"
    for below, label in ((3, "under_3"), (6, "3-5"), (11, "6-10"), (21, "11-20")):
        if years < below:
            return label
    return "21+"


class Participant(Base):
    """One experiment session of one participant."""

    __tablename__ = "participants"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # active | completed | excluded | withdrawn
    status: Mapped[str] = mapped_column(String(16), default="active")
    exclusion_reason: Mapped[str | None] = mapped_column(String(64))

    lang: Mapped[str] = mapped_column(String(8), default="he")
    # Group the recruitment link was meant for (lay | professional | unknown).
    recruitment_group: Mapped[str] = mapped_column(String(16), default="unknown")
    recruitment_source: Mapped[str | None] = mapped_column(String(64))

    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str | None] = mapped_column(String(32))

    user_agent: Mapped[str | None] = mapped_column(Text)
    screen: Mapped[dict | None] = mapped_column(JSON)  # width, height, dpr, window size
    px_per_cm: Mapped[float | None] = mapped_column(Float)
    viewing_distance_cm: Mapped[float | None] = mapped_column(Float)
    gaze_provider: Mapped[str | None] = mapped_column(String(32))

    seed: Mapped[int] = mapped_column(Integer)
    stimulus_order: Mapped[list] = mapped_column(JSON)
    recalibrations_used: Mapped[int] = mapped_column(Integer, default=0)

    demographics: Mapped[Demographics | None] = relationship(back_populates="participant", uselist=False)
    calibrations: Mapped[list[Calibration]] = relationship(back_populates="participant")
    trials: Mapped[list[Trial]] = relationship(back_populates="participant")


class Demographics(Base):
    __tablename__ = "demographics"

    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), primary_key=True)
    age_range: Mapped[str] = mapped_column(String(8))  # see age_range()
    gender: Mapped[str] = mapped_column(String(16))
    dog_owner: Mapped[str] = mapped_column(String(16))  # current | past | never
    profession: Mapped[str] = mapped_column(String(32))  # none | veterinarian | trainer | other
    years_range: Mapped[str] = mapped_column(String(8), default="none")  # see years_range()
    # Derived on the server from the answers above.
    group: Mapped[str] = mapped_column(String(16))  # lay | professional | ineligible
    vision_corrected: Mapped[str | None] = mapped_column(String(16))  # none | glasses | lenses
    country: Mapped[str | None] = mapped_column(String(64))
    # Added for the meeting questionnaire; NULL in rows from before it.
    labrador_owner: Mapped[str | None] = mapped_column(String(8))  # yes | no
    body_language_familiarity: Mapped[int | None] = mapped_column(Integer)  # 1..5

    participant: Mapped[Participant] = relationship(back_populates="demographics")


class WithdrawalCode(Base):
    """Lets a participant delete their data after the session has ended.

    Only a SHA-256 hash of the code is stored; the code itself is shown once,
    to the participant.
    """

    __tablename__ = "withdrawal_codes"

    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), unique=True)


class OpenAnswers(Base):
    """Free-text answers after the last trial. Either may be empty (NULL)."""

    __tablename__ = "open_answers"

    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    positive_signs: Mapped[str | None] = mapped_column(Text)  # what indicates a positive state
    negative_signs: Mapped[str | None] = mapped_column(Text)  # what indicates a negative state


class Calibration(Base):
    """One validation measurement (after calibration or as a drift check)."""

    __tablename__ = "calibrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    kind: Mapped[str] = mapped_column(String(16))  # initial | recalibration | drift
    after_trial: Mapped[int | None] = mapped_column(Integer)
    accuracy_px: Mapped[float] = mapped_column(Float)
    precision_px: Mapped[float] = mapped_column(Float)
    accuracy_deg: Mapped[float | None] = mapped_column(Float)
    precision_deg: Mapped[float | None] = mapped_column(Float)
    sampling_hz: Mapped[float] = mapped_column(Float)
    passed: Mapped[bool] = mapped_column(Boolean)
    points: Mapped[list] = mapped_column(JSON)  # per-point summary + raw samples

    participant: Mapped[Participant] = relationship(back_populates="calibrations")


class Trial(Base):
    __tablename__ = "trials"
    __table_args__ = (UniqueConstraint("participant_id", "trial_index"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    trial_index: Mapped[int] = mapped_column(Integer)
    stimulus_id: Mapped[str] = mapped_column(String(64))
    lang: Mapped[str] = mapped_column(String(8))

    response: Mapped[str] = mapped_column(String(16))  # positive | negative
    confidence: Mapped[int] = mapped_column(Integer)  # 1..5
    self_report_aois: Mapped[list] = mapped_column(JSON)
    rt_ms: Mapped[float] = mapped_column(Float)  # response screen onset -> answer
    stimulus_duration_ms: Mapped[float] = mapped_column(Float)

    # Image rectangle on screen during presentation (CSS px, viewport coords).
    image_rect: Mapped[dict] = mapped_column(JSON)
    viewport: Mapped[dict] = mapped_column(JSON)
    # Gaze samples: list of [t_ms_from_onset, x_px, y_px] in viewport coords.
    gaze: Mapped[list] = mapped_column(JSON)
    n_samples: Mapped[int] = mapped_column(Integer)
    sampling_hz: Mapped[float] = mapped_column(Float)
    gaze_on_image_ratio: Mapped[float] = mapped_column(Float)
    quality_flags: Mapped[list] = mapped_column(JSON)  # e.g. ["low_sampling_rate", "focus_lost"]

    participant: Mapped[Participant] = relationship(back_populates="trials")


class Event(Base):
    """Free-form session events: fullscreen exits, tab switches, errors."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    type: Mapped[str] = mapped_column(String(32))
    trial_index: Mapped[int | None] = mapped_column(Integer)
    data: Mapped[dict | None] = mapped_column(JSON)


class LabRun(Base):
    """One gaze accuracy test from /admin. Not linked to any participant."""

    __tablename__ = "lab_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # Setup
    device: Mapped[str] = mapped_column(String(64))
    screen_inches: Mapped[float] = mapped_column(Float)
    resolution_width: Mapped[int] = mapped_column(Integer)  # physical px
    resolution_height: Mapped[int] = mapped_column(Integer)
    device_pixel_ratio: Mapped[float] = mapped_column(Float)
    viewport_width: Mapped[float] = mapped_column(Float)  # CSS px, full screen
    viewport_height: Mapped[float] = mapped_column(Float)
    browser: Mapped[str] = mapped_column(String(64))
    distance_cm: Mapped[float] = mapped_column(Float)
    lighting: Mapped[str] = mapped_column(String(16))  # day | night | lamp
    gaze_provider: Mapped[str] = mapped_column(String(32))  # webgazer | mouse
    px_per_cm: Mapped[float] = mapped_column(Float)  # CSS px
    px_per_cm_source: Mapped[str] = mapped_column(String(16))  # screen_size | card
    calibration_points: Mapped[int] = mapped_column(Integer)
    grid_cols: Mapped[int] = mapped_column(Integer)
    grid_rows: Mapped[int] = mapped_column(Integer)
    window_ms: Mapped[float] = mapped_column(Float)

    # Results
    validation_deg: Mapped[float | None] = mapped_column(Float)  # the participants' 5-point check
    sampling_hz: Mapped[float] = mapped_column(Float)
    n_points: Mapped[int] = mapped_column(Integer)
    n_valid: Mapped[int] = mapped_column(Integer)
    hit_rate: Mapped[float] = mapped_column(Float)
    mean_error_cm: Mapped[float | None] = mapped_column(Float)
    median_error_cm: Mapped[float | None] = mapped_column(Float)
    mean_error_deg: Mapped[float | None] = mapped_column(Float)
    median_error_deg: Mapped[float | None] = mapped_column(Float)
    aoi85_cm: Mapped[float | None] = mapped_column(Float)

    # Bias correction, fitted on its own 3 x 3 grid. The results above are from
    # raw gaze, corrected_* from corrected gaze (equal to raw if the fit was
    # rejected). All empty for runs from before the correction existed.
    correction_status: Mapped[str | None] = mapped_column(String(16))  # ok | too_few_points | degenerate | extreme
    correction_n_valid: Mapped[int | None] = mapped_column(Integer)
    correction_coefficients: Mapped[list | None] = mapped_column(JSON)  # [a, b, c, d, e, f], CSS px
    correction_points: Mapped[list | None] = mapped_column(JSON)  # as received, with raw samples
    corrected_hit_rate: Mapped[float | None] = mapped_column(Float)
    corrected_mean_error_cm: Mapped[float | None] = mapped_column(Float)
    corrected_median_error_cm: Mapped[float | None] = mapped_column(Float)
    corrected_mean_error_deg: Mapped[float | None] = mapped_column(Float)
    corrected_median_error_deg: Mapped[float | None] = mapped_column(Float)
    corrected_aoi85_cm: Mapped[float | None] = mapped_column(Float)

    points: Mapped[list[LabPoint]] = relationship(order_by="LabPoint.order_index")


class LabPoint(Base):
    """One key press in a lab run. Positions are viewport CSS px."""

    __tablename__ = "lab_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("lab_runs.id"), index=True)
    order_index: Mapped[int] = mapped_column(Integer)  # order shown
    row: Mapped[int] = mapped_column(Integer)
    col: Mapped[int] = mapped_column(Integer)
    target_x: Mapped[float] = mapped_column(Float)
    target_y: Mapped[float] = mapped_column(Float)
    width: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    gaze_x: Mapped[float | None] = mapped_column(Float)
    gaze_y: Mapped[float | None] = mapped_column(Float)
    dx_px: Mapped[float | None] = mapped_column(Float)
    dy_px: Mapped[float | None] = mapped_column(Float)
    error_px: Mapped[float | None] = mapped_column(Float)
    error_cm: Mapped[float | None] = mapped_column(Float)
    error_deg: Mapped[float | None] = mapped_column(Float)
    hit: Mapped[bool] = mapped_column(Boolean)
    n_samples: Mapped[int] = mapped_column(Integer)  # inside the window
    samples: Mapped[list] = mapped_column(JSON)  # all since shown: [t_ms from press, x_px, y_px]
    corrected_gaze_x: Mapped[float | None] = mapped_column(Float)
    corrected_gaze_y: Mapped[float | None] = mapped_column(Float)
    corrected_dx_px: Mapped[float | None] = mapped_column(Float)
    corrected_dy_px: Mapped[float | None] = mapped_column(Float)
    corrected_error_px: Mapped[float | None] = mapped_column(Float)
    corrected_error_cm: Mapped[float | None] = mapped_column(Float)
    corrected_error_deg: Mapped[float | None] = mapped_column(Float)
    corrected_hit: Mapped[bool | None] = mapped_column(Boolean)
