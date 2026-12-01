"""Gaze data quality metrics.

Definitions follow common eye-tracking practice (Holmqvist et al., 2012):

* accuracy  - distance between the mean gaze position and the target;
* precision - root-mean-square distance of samples from their own mean
  (spatial dispersion, "SD precision").

Pixel values are converted to degrees of visual angle with the participant's
measured pixel density and the viewing distance.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

# Fallback pixel density (CSS reference pixel, 96 px/inch) when the
# participant skipped the on-screen card measurement.
CSS_PX_PER_CM = 96 / 2.54
MIN_SAMPLES_PER_POINT = 3

Sample = Sequence[float]  # (t_ms, x_px, y_px)


def px_to_deg(px: float, px_per_cm: float, distance_cm: float) -> float:
    return math.degrees(math.atan((px / px_per_cm) / distance_cm))


@dataclass
class PointQuality:
    target_x: float
    target_y: float
    n_samples: int
    mean_x: float | None
    mean_y: float | None
    accuracy_px: float | None
    precision_px: float | None

    @property
    def valid(self) -> bool:
        return self.accuracy_px is not None


def point_quality(target_x: float, target_y: float, samples: Sequence[Sample]) -> PointQuality:
    xs = [s[1] for s in samples if math.isfinite(s[1]) and math.isfinite(s[2])]
    ys = [s[2] for s in samples if math.isfinite(s[1]) and math.isfinite(s[2])]
    n = len(xs)
    if n < MIN_SAMPLES_PER_POINT:
        return PointQuality(target_x, target_y, n, None, None, None, None)
    mx, my = sum(xs) / n, sum(ys) / n
    acc = math.hypot(mx - target_x, my - target_y)
    prec = math.sqrt(sum((x - mx) ** 2 + (y - my) ** 2 for x, y in zip(xs, ys)) / n)
    return PointQuality(target_x, target_y, n, mx, my, acc, prec)


def sampling_rate_hz(samples: Sequence[Sample]) -> float:
    """Effective rate from sample timestamps (ms)."""
    if len(samples) < 2:
        return 0.0
    span = samples[-1][0] - samples[0][0]
    return (len(samples) - 1) / span * 1000 if span > 0 else 0.0


@dataclass
class ValidationResult:
    accuracy_px: float
    precision_px: float
    accuracy_deg: float
    precision_deg: float
    sampling_hz: float
    valid_points: int
    total_points: int
    passed: bool
    points: list[PointQuality]


def evaluate_validation(
    points: Sequence[tuple[float, float, Sequence[Sample]]],
    px_per_cm: float | None,
    distance_cm: float,
    threshold_deg: float,
    min_sampling_hz: float,
) -> ValidationResult:
    """Score a validation run.

    A run passes when every point produced enough samples, the mean accuracy
    is within ``threshold_deg`` and the sampling rate is high enough. A point
    without data counts as a failure rather than being dropped, so a
    participant cannot pass by looking away from hard-to-track corners.
    """
    qualities = [point_quality(tx, ty, s) for tx, ty, s in points]
    valid = [q for q in qualities if q.valid]
    density = px_per_cm or CSS_PX_PER_CM
    rates = [sampling_rate_hz(s) for _, _, s in points if len(s) >= 2]
    rate = sum(rates) / len(rates) if rates else 0.0

    if valid:
        acc_px = sum(q.accuracy_px for q in valid) / len(valid)
        prec_px = sum(q.precision_px for q in valid) / len(valid)
    else:
        acc_px = prec_px = float("inf")
    acc_deg = px_to_deg(acc_px, density, distance_cm) if math.isfinite(acc_px) else float("inf")
    prec_deg = px_to_deg(prec_px, density, distance_cm) if math.isfinite(prec_px) else float("inf")

    passed = (
        len(valid) == len(qualities)
        and len(qualities) > 0
        and acc_deg <= threshold_deg
        and rate >= min_sampling_hz
    )
    return ValidationResult(acc_px, prec_px, acc_deg, prec_deg, rate, len(valid), len(qualities), passed, qualities)


@dataclass
class TrialQuality:
    n_samples: int
    sampling_hz: float
    on_image_ratio: float
    flags: list[str]


def trial_quality(
    samples: Sequence[Sample],
    image_rect: dict,
    stimulus_ms: float,
    min_sampling_hz: float,
    client_flags: Sequence[str] = (),
) -> TrialQuality:
    left, top = image_rect["left"], image_rect["top"]
    right, bottom = left + image_rect["width"], top + image_rect["height"]
    on_image = sum(1 for _, x, y in samples if left <= x <= right and top <= y <= bottom)
    n = len(samples)
    ratio = on_image / n if n else 0.0
    rate = n / (stimulus_ms / 1000) if stimulus_ms > 0 else 0.0
    flags = sorted(set(client_flags))
    if n == 0:
        flags.append("no_gaze")
    elif rate < min_sampling_hz:
        flags.append("low_sampling_rate")
    if n and ratio < 0.5:
        flags.append("mostly_off_image")
    return TrialQuality(n, rate, ratio, flags)
