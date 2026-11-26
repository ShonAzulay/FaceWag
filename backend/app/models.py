"""Database tables.

Privacy: no table stores names, e-mails, IP addresses or video. A participant
is identified only by a random UUID generated on the server.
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
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(16))
    dog_owner: Mapped[str] = mapped_column(String(16))  # current | past | never
    profession: Mapped[str] = mapped_column(String(32))  # none | veterinarian | trainer | other
    years_experience: Mapped[float] = mapped_column(Float, default=0)
    # Derived on the server from the answers above.
    group: Mapped[str] = mapped_column(String(16))  # lay | professional | ineligible
    vision_corrected: Mapped[str | None] = mapped_column(String(16))  # none | glasses | lenses
    country: Mapped[str | None] = mapped_column(String(64))

    participant: Mapped[Participant] = relationship(back_populates="demographics")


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
