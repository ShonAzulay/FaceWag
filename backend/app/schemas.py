"""Request and response bodies. All input is validated and size-limited here."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from .stimuli import AOI_NAMES

Lang = Literal["he", "en"]
Finite = Annotated[float, Field(allow_inf_nan=False)]
SampleT = tuple[Finite, Finite, Finite]  # (t_ms, x_px, y_px)


class ScreenInfo(BaseModel):
    screen_width: int = Field(ge=200, le=20000)
    screen_height: int = Field(ge=200, le=20000)
    window_width: int = Field(ge=200, le=20000)
    window_height: int = Field(ge=200, le=20000)
    device_pixel_ratio: float = Field(gt=0, le=10)


class SessionCreate(BaseModel):
    lang: Lang = "he"
    recruitment_group: Literal["lay", "professional", "unknown"] = "unknown"
    recruitment_source: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_.-]*$")
    user_agent: str | None = Field(default=None, max_length=512)
    screen: ScreenInfo
    # "mouse" and "webgazer_debug" are development modes; exclude from analysis.
    gaze_provider: Literal["webgazer", "webgazer_debug", "mouse"] = "webgazer"


class ExperimentConfig(BaseModel):
    fixation_ms: int
    stimulus_ms: int
    break_every: int
    drift_check_every: int
    validation_threshold_deg: float
    max_recalibrations: int
    n_trials: int
    aois: list[str]
    consent_version: str
    placeholder_stimuli: bool
    practice_images: list[str]  # URLs, shown before the trials; nothing about them is saved


class SessionCreated(BaseModel):
    participant_id: str
    # Shown to the participant once; the server keeps only its hash.
    withdrawal_code: str
    config: ExperimentConfig


class WithdrawByCodeIn(BaseModel):
    code: str = Field(max_length=32)


class ConsentIn(BaseModel):
    agreed: Literal[True]
    consent_version: str = Field(max_length=32)


class DemographicsIn(BaseModel):
    age: int = Field(ge=18, le=120)
    gender: Literal["female", "male", "other", "prefer_not"]
    dog_owner: Literal["current", "past", "never"]
    profession: Literal["none", "veterinarian", "trainer", "other_dog_related"]
    years_experience: float = Field(default=0, ge=0, le=80)
    vision_corrected: Literal["none", "glasses", "lenses"] | None = None
    country: str | None = Field(default=None, max_length=64)
    labrador_owner: Literal["yes", "no"]
    body_language_familiarity: int = Field(ge=1, le=5)


class OpenAnswersIn(BaseModel):
    positive_signs: str | None = Field(default=None, max_length=1000)
    negative_signs: str | None = Field(default=None, max_length=1000)

    @field_validator("positive_signs", "negative_signs")
    @classmethod
    def _blank_is_none(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


class DemographicsOut(BaseModel):
    group: Literal["lay", "professional", "ineligible"]


class ScreenCalibrationIn(BaseModel):
    px_per_cm: float = Field(ge=10, le=400)
    viewing_distance_cm: float | None = Field(default=None, ge=25, le=150)
    screen: ScreenInfo | None = None


class ValidationPointIn(BaseModel):
    target_x: Finite
    target_y: Finite
    samples: list[SampleT] = Field(max_length=2000)


class ValidationIn(BaseModel):
    kind: Literal["initial", "recalibration", "drift"]
    after_trial: int | None = Field(default=None, ge=0)
    points: list[ValidationPointIn] = Field(min_length=1, max_length=25)


class ValidationOut(BaseModel):
    passed: bool
    accuracy_deg: float | None
    precision_deg: float | None
    accuracy_px: float | None
    sampling_hz: float
    action: Literal["continue", "recalibrate", "exclude"]
    recalibrations_left: int


class StimulusOut(BaseModel):
    trial_index: int
    stimulus_id: str
    url: str


class TrialIn(BaseModel):
    trial_index: int = Field(ge=0)
    stimulus_id: str = Field(max_length=64)
    lang: Lang
    response: Literal["positive", "negative"]
    confidence: int = Field(ge=1, le=5)
    self_report_aois: list[str] = Field(max_length=6)
    rt_ms: float = Field(ge=0, le=3_600_000)
    stimulus_duration_ms: float = Field(ge=0, le=600_000)
    image_rect: dict[str, Finite]
    viewport: dict[str, Finite]
    gaze: list[SampleT] = Field(max_length=20000)
    client_flags: list[Literal["focus_lost", "fullscreen_exit", "face_lost", "late_frame"]] = Field(
        default_factory=list, max_length=10
    )

    @field_validator("self_report_aois")
    @classmethod
    def _aois(cls, v: list[str]) -> list[str]:
        allowed = set(AOI_NAMES) | {"other", "whole_face"}
        bad = set(v) - allowed
        if bad:
            raise ValueError(f"unknown AOIs: {sorted(bad)}")
        return sorted(set(v))

    @field_validator("image_rect")
    @classmethod
    def _rect(cls, v: dict[str, float]) -> dict[str, float]:
        if not {"left", "top", "width", "height"} <= v.keys() or v["width"] <= 0 or v["height"] <= 0:
            raise ValueError("image_rect needs left, top, width>0, height>0")
        return {k: v[k] for k in ("left", "top", "width", "height")}


class TrialOut(BaseModel):
    trial_index: int
    n_samples: int
    sampling_hz: float
    quality_flags: list[str]
    drift_check_due: bool


class EventIn(BaseModel):
    type: str = Field(pattern=r"^[a-z_]{1,32}$")
    trial_index: int | None = Field(default=None, ge=0)
    data: dict | None = None

    @field_validator("data")
    @classmethod
    def _small(cls, v: dict | None) -> dict | None:
        if v is not None and len(repr(v)) > 2000:
            raise ValueError("event data too large")
        return v


class LangIn(BaseModel):
    lang: Lang
