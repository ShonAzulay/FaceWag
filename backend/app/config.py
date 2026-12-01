"""Runtime configuration, read from environment variables with safe defaults.

Every experiment parameter that a researcher may want to change without
touching code lives here. Values are documented in README.md.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw else default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "FACEWAG_DATABASE_URL", f"sqlite:///{ROOT_DIR / 'data' / 'facewag.db'}"
        )
    )
    # Token required for the researcher export endpoints. Empty disables them.
    admin_token: str = field(default_factory=lambda: os.getenv("FACEWAG_ADMIN_TOKEN", ""))
    stimuli_dir: Path = field(
        default_factory=lambda: Path(os.getenv("FACEWAG_STIMULI_DIR", ROOT_DIR / "stimuli"))
    )
    frontend_dir: Path = ROOT_DIR / "frontend"

    # --- Data quality ---------------------------------------------------
    # Mean validation error (degrees of visual angle) above which a session
    # must be recalibrated. Webcam trackers typically reach ~3-4 degrees.
    validation_threshold_deg: float = field(
        default_factory=lambda: _env_float("FACEWAG_VALIDATION_THRESHOLD_DEG", 4.5)
    )
    # Recalibration attempts allowed after a failed validation before exclusion.
    max_recalibrations: int = field(default_factory=lambda: _env_int("FACEWAG_MAX_RECALIBRATIONS", 2))
    # A drift check (short validation) is run every N trials. 0 disables it.
    drift_check_every: int = field(default_factory=lambda: _env_int("FACEWAG_DRIFT_CHECK_EVERY", 10))
    # Assumed viewing distance; participants are instructed to sit at arm's length.
    default_viewing_distance_cm: float = field(
        default_factory=lambda: _env_float("FACEWAG_VIEWING_DISTANCE_CM", 60.0)
    )
    # Minimum gaze sampling rate (Hz) for a trial to count as usable.
    min_sampling_hz: float = field(default_factory=lambda: _env_float("FACEWAG_MIN_SAMPLING_HZ", 10.0))

    # --- Trial timing ---------------------------------------------------
    fixation_ms: int = field(default_factory=lambda: _env_int("FACEWAG_FIXATION_MS", 1000))
    stimulus_ms: int = field(default_factory=lambda: _env_int("FACEWAG_STIMULUS_MS", 5000))
    # A break screen is shown every N trials. 0 disables breaks.
    break_every: int = field(default_factory=lambda: _env_int("FACEWAG_BREAK_EVERY", 20))

    # --- Participants ---------------------------------------------------
    min_professional_years: float = field(
        default_factory=lambda: _env_float("FACEWAG_MIN_PROFESSIONAL_YEARS", 3.0)
    )

    # --- Request limits -------------------------------------------------
    max_samples_per_trial: int = 20000
    max_samples_per_validation_point: int = 2000


def get_settings() -> Settings:
    return Settings()
