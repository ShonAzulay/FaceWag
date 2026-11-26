import math

import pytest

from backend.app.metrics import evaluate_validation, point_quality, px_to_deg, sampling_rate_hz, trial_quality
from tests.conftest import samples_at


def test_px_to_deg_known_value():
    # 1 cm at 57.3 cm is ~1 degree.
    assert px_to_deg(40, 40, 57.2958) == pytest.approx(1.0, abs=0.01)


def test_point_quality_accuracy_and_precision():
    q = point_quality(100, 100, samples_at(110, 100, jitter=3))
    assert q.accuracy_px == pytest.approx(10, abs=0.01)
    assert q.precision_px == pytest.approx(math.sqrt(18), abs=0.01)


def test_point_without_samples_is_invalid():
    assert not point_quality(0, 0, []).valid


def test_sampling_rate():
    assert sampling_rate_hz(samples_at(0, 0, n=31, hz=30)) == pytest.approx(30, rel=0.01)


def _points(offset):
    return [(x, y, samples_at(x + offset, y)) for x, y in [(100, 100), (500, 500)]]


def test_validation_pass_and_fail_by_threshold():
    ok = evaluate_validation(_points(20), px_per_cm=40, distance_cm=60, threshold_deg=4.5, min_sampling_hz=10)
    assert ok.passed and ok.accuracy_deg < 1
    bad = evaluate_validation(_points(400), px_per_cm=40, distance_cm=60, threshold_deg=4.5, min_sampling_hz=10)
    assert not bad.passed and bad.accuracy_deg > 4.5


def test_validation_fails_if_any_point_has_no_data():
    pts = _points(0) + [(900, 900, [])]
    res = evaluate_validation(pts, px_per_cm=40, distance_cm=60, threshold_deg=4.5, min_sampling_hz=10)
    assert not res.passed and res.valid_points == 2


def test_validation_fails_on_low_sampling_rate():
    pts = [(x, y, samples_at(x, y, hz=5)) for x, y in [(100, 100), (500, 500)]]
    res = evaluate_validation(pts, px_per_cm=40, distance_cm=60, threshold_deg=4.5, min_sampling_hz=10)
    assert not res.passed


def test_trial_quality_flags():
    rect = {"left": 0, "top": 0, "width": 100, "height": 100}
    q = trial_quality([[0, 50, 50]] * 100, rect, 5000, 10)
    assert q.on_image_ratio == 1 and q.flags == []
    off = trial_quality([[0, 500, 500]] * 100, rect, 5000, 10, ["focus_lost"])
    assert "mostly_off_image" in off.flags and "focus_lost" in off.flags
    assert "no_gaze" in trial_quality([], rect, 5000, 10).flags
