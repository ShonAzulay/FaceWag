"""Stimulus manifest loading and validation.

The manifest (stimuli/stimuli.json) holds the ground truth and the model's
output for every image. It is read only on the server: participants receive
image ids and URLs, never labels or model predictions.

Practice images live in stimuli/practice/. They are shown before the trials,
have no labels, and must not be any of the experiment images.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

AOI_NAMES = ("eyes", "ears", "forehead", "nose_mouth")
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".svg")
State = Literal["positive", "negative"]

Point = tuple[float, float]


class Stimulus(BaseModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    file: str
    dog_id: str
    true_state: State
    model_prediction: State
    model_confidence: float | None = Field(default=None, ge=0, le=1)
    # Was this frame from a dog held out of the model's training data?
    # Required to be true for real studies (see README, "model predictions").
    model_unseen_dog: bool | None = None
    source: str | None = None
    # AOI polygons in normalized image coordinates (0..1), keyed by AOI name.
    aoi_polygons: dict[str, list[list[Point]]] = Field(default_factory=dict)
    # Share of the model's attention map falling inside each AOI.
    model_aoi_attention: dict[str, float] = Field(default_factory=dict)

    @property
    def model_correct(self) -> bool:
        return self.model_prediction == self.true_state

    @field_validator("file")
    @classmethod
    def _relative_image(cls, v: str) -> str:
        p = Path(v)
        if p.is_absolute() or ".." in p.parts or p.parts[:1] != ("images",):
            raise ValueError("file must be a relative path inside images/")
        return p.as_posix()

    @field_validator("aoi_polygons", "model_aoi_attention")
    @classmethod
    def _known_aois(cls, v: dict) -> dict:
        unknown = set(v) - set(AOI_NAMES)
        if unknown:
            raise ValueError(f"unknown AOI names: {sorted(unknown)}")
        return v


class StimulusSet(BaseModel):
    version: str
    placeholder: bool = False
    stimuli: list[Stimulus] = Field(min_length=1)
    # File names in stimuli/practice/, in display order. Set when loading.
    practice_files: list[str] = Field(default_factory=list, exclude=True)

    @model_validator(mode="after")
    def _unique_ids(self) -> StimulusSet:
        ids = [s.id for s in self.stimuli]
        if len(ids) != len(set(ids)):
            raise ValueError("stimulus ids must be unique")
        return self

    def by_id(self) -> dict[str, Stimulus]:
        return {s.id: s for s in self.stimuli}

    def check_files(self, stimuli_dir: Path) -> list[str]:
        return [s.file for s in self.stimuli if not (stimuli_dir / s.file).is_file()]


@lru_cache(maxsize=4)
def load_stimulus_set(stimuli_dir: Path) -> StimulusSet:
    raw = json.loads((stimuli_dir / "stimuli.json").read_text(encoding="utf-8"))
    stim_set = StimulusSet.model_validate(raw)
    missing = stim_set.check_files(stimuli_dir)
    if missing:
        raise FileNotFoundError(f"stimulus images missing: {missing}")
    stim_set.practice_files = practice_files(stimuli_dir, stim_set)
    return stim_set


def practice_files(stimuli_dir: Path, stim_set: StimulusSet) -> list[str]:
    """Practice image names, sorted. Fails if one has the same content as an
    experiment image, so a practice answer can never be about a real stimulus."""
    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    experiment = {digest(stimuli_dir / s.file) for s in stim_set.stimuli}
    files = sorted(p for p in (stimuli_dir / "practice").iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    reused = [p.name for p in files if digest(p) in experiment]
    if reused:
        raise ValueError(f"practice images are also experiment images: {reused}")
    return [p.name for p in files]


def point_in_polygon(x: float, y: float, polygon: list[Point]) -> bool:
    """Ray casting test; polygon in the same normalized coordinates as (x, y)."""
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_cross:
                inside = not inside
    return inside


def aoi_of(stimulus: Stimulus, x: float, y: float) -> str | None:
    """AOI containing a normalized image point, or None (face/background)."""
    for name in AOI_NAMES:
        for polygon in stimulus.aoi_polygons.get(name, []):
            if point_in_polygon(x, y, polygon):
                return name
    return None
