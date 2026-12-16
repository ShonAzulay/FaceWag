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
import statistics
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


# --- Admin Lab ----------------------------------------------------------

# Two-sided 95% t values for 1..30 degrees of freedom; 1.96 beyond that.
T95 = (
    12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
    2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
    2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042,
)
MIN_STABLE_RUNS = 3


def px_per_cm_from_diagonal(width_px: float, height_px: float, inches: float) -> float:
    """CSS px per cm, from the full-screen viewport and the screen diagonal.

    Gaze is measured in CSS px. The full-screen viewport is the whole screen
    in the same unit, so Windows display scaling (devicePixelRatio) and
    browser zoom are already accounted for.
    """
    return math.hypot(width_px, height_px) / (inches * 2.54)


@dataclass
class LabPointResult:
    n_samples: int
    gaze_x: float | None
    gaze_y: float | None
    dx_px: float | None  # gaze minus target; positive = right of it
    dy_px: float | None  # positive = below it
    error_px: float | None
    error_cm: float | None
    error_deg: float | None
    hit: bool
    sample_distances_px: list[float]


def lab_point(
    target: tuple[float, float],
    rect_size: tuple[float, float],
    samples: Sequence[Sample],
    window_ms: float,
    px_per_cm: float,
    distance_cm: float,
) -> LabPointResult:
    """Score one key press. Sample times are relative to the press (0 = press).

    Only the window before the press counts: the eyes may move on right after.
    """
    used = [s for s in samples if -window_ms <= s[0] <= 0]
    q = point_quality(*target, used)
    if not q.valid:
        return LabPointResult(q.n_samples, None, None, None, None, None, None, None, False, [])
    dx, dy = q.mean_x - target[0], q.mean_y - target[1]
    return LabPointResult(
        n_samples=q.n_samples,
        gaze_x=q.mean_x,
        gaze_y=q.mean_y,
        dx_px=dx,
        dy_px=dy,
        error_px=q.accuracy_px,
        error_cm=q.accuracy_px / px_per_cm,
        error_deg=px_to_deg(q.accuracy_px, px_per_cm, distance_cm),
        hit=abs(dx) <= rect_size[0] / 2 and abs(dy) <= rect_size[1] / 2,
        sample_distances_px=[math.hypot(s[1] - target[0], s[2] - target[1]) for s in used],
    )


# Limits for a believable correction. Refits on 9 of the 20 points of the first
# real runs gave scales of 0.9-1.7 and cross terms up to about 0.3.
MIN_CORRECTION_POINTS = 6
CORRECTION_SCALE = (0.5, 2.0)
CORRECTION_MAX_CROSS = 0.5


@dataclass
class Correction:
    """x' = a*x + b*y + c, y' = d*x + e*y + f. Applied only when status is "ok"."""

    status: str  # ok | too_few_points | degenerate | extreme
    n_valid: int
    coefficients: list[float] | None = None  # [a, b, c, d, e, f]; also kept when rejected as extreme

    def apply(self, samples: Sequence[Sample]) -> list[Sample]:
        if self.status != "ok":
            return list(samples)
        a, b, c, d, e, f = self.coefficients
        return [[t, a * x + b * y + c, d * x + e * y + f] for t, x, y in samples]


def fit_correction(pairs: Sequence[tuple[tuple[float, float], tuple[float, float]]]) -> Correction:
    """Least-squares affine map from estimated gaze to true targets.

    ``pairs`` holds (gaze, target) for the valid correction points. The shift
    (c, f) has no limit of its own: a large but consistent shift is exactly
    what the correction is for.
    """
    n = len(pairs)
    if n < MIN_CORRECTION_POINTS:
        return Correction("too_few_points", n)
    mx, my = (statistics.fmean(g[i] for g, _ in pairs) for i in (0, 1))
    xs, ys = [g[0] - mx for g, _ in pairs], [g[1] - my for g, _ in pairs]
    sxx, syy = sum(x * x for x in xs), sum(y * y for y in ys)
    sxy = sum(x * y for x, y in zip(xs, ys))
    det = sxx * syy - sxy * sxy
    if det <= 1e-6 * sxx * syy:  # all gaze at one spot or along one line
        return Correction("degenerate", n)

    def axis(i: int) -> tuple[float, float, float]:
        mean = statistics.fmean(target[i] for _, target in pairs)
        sxt = sum(x * (target[i] - mean) for x, (_, target) in zip(xs, pairs))
        syt = sum(y * (target[i] - mean) for y, (_, target) in zip(ys, pairs))
        kx, ky = (syy * sxt - sxy * syt) / det, (sxx * syt - sxy * sxt) / det
        return kx, ky, mean - kx * mx - ky * my

    (a, b, c), (d, e, f) = axis(0), axis(1)
    low, high = CORRECTION_SCALE
    believable = low <= a <= high and low <= e <= high and max(abs(b), abs(d)) <= CORRECTION_MAX_CROSS
    return Correction("ok" if believable else "extreme", n, [a, b, c, d, e, f])


def radius_containing(distances: Sequence[float], share: float) -> float | None:
    """Smallest radius that contains at least ``share`` of the distances."""
    if not distances:
        return None
    return sorted(distances)[math.ceil(share * len(distances)) - 1]


@dataclass
class LabSummary:
    n_points: int
    n_valid: int
    hit_rate: float
    mean_error_cm: float | None
    median_error_cm: float | None
    mean_error_deg: float | None
    median_error_deg: float | None
    # Radius around the target that holds 85% of the single gaze samples.
    aoi85_cm: float | None


def lab_summary(points: Sequence[LabPointResult], px_per_cm: float) -> LabSummary:
    valid = [p for p in points if p.error_px is not None]
    cm, deg = [p.error_cm for p in valid], [p.error_deg for p in valid]
    radius_px = radius_containing([d for p in valid for d in p.sample_distances_px], 0.85)
    return LabSummary(
        n_points=len(points),
        n_valid=len(valid),
        hit_rate=sum(p.hit for p in points) / len(points),
        mean_error_cm=statistics.fmean(cm) if cm else None,
        median_error_cm=statistics.median(cm) if cm else None,
        mean_error_deg=statistics.fmean(deg) if deg else None,
        median_error_deg=statistics.median(deg) if deg else None,
        aoi85_cm=None if radius_px is None else radius_px / px_per_cm,
    )


@dataclass
class Stability:
    n: int
    mean: float
    half_width: float | None  # of the 95% confidence interval; None for one run
    stable: bool
    runs_needed: int  # more runs, assuming the spread so far stays the same


def stability(values: Sequence[float], target: float) -> Stability:
    """95% confidence interval of the mean over runs, and runs still needed
    until it is at most ``target`` on each side."""

    def half_width(n: int) -> float:
        return (T95[n - 2] if n - 2 < len(T95) else 1.96) * sd / math.sqrt(n)

    n, mean = len(values), statistics.fmean(values)
    if n < 2:
        return Stability(n, mean, None, False, MIN_STABLE_RUNS - n)
    sd = statistics.stdev(values)
    total = max(n, MIN_STABLE_RUNS)
    while half_width(total) > target:
        total += 1
    return Stability(n, mean, half_width(n), total == n, total - n)
