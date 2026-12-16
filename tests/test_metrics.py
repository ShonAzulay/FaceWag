import math

import pytest

from backend.app.metrics import (
    evaluate_validation, lab_point, lab_summary, point_quality, px_per_cm_from_diagonal, px_to_deg, radius_containing,
    sampling_rate_hz, stability, trial_quality,
)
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


# --- Admin Lab ---------------------------------------------------------


@pytest.mark.parametrize("width, height", [(1920, 1080), (1536, 864), (1280, 720)])  # Windows at 100%, 125%, 150%
def test_px_per_cm_follows_display_scaling(width, height):
    density = px_per_cm_from_diagonal(width, height, 24)
    # A 24" 16:9 panel is 53.13 cm wide, whatever the scaling.
    assert width / density == pytest.approx(53.13, abs=0.01)


def _lab(samples, target=(500, 500), rect=(400, 100), window_ms=500):
    return lab_point(target, rect, samples, window_ms, px_per_cm=40, distance_cm=60)


def test_lab_point_reports_error_in_all_units_and_direction():
    p = _lab([[-400, 538, 530], [-200, 542, 530], [-10, 540, 530]])
    assert (p.gaze_x, p.gaze_y) == (540, 530)
    assert (p.dx_px, p.dy_px) == (40, 30)
    assert p.error_px == pytest.approx(50)
    assert p.error_cm == pytest.approx(1.25)
    assert p.error_deg == pytest.approx(math.degrees(math.atan(1.25 / 60)))


def test_lab_point_uses_only_the_window_before_the_press():
    late = [[20, 9000, 9000]]
    early = [[-900, 0, 0], [-501, 0, 0]]
    p = _lab(early + [[-500, 500, 500], [-250, 500, 500], [0, 500, 500]] + late)
    assert p.n_samples == 3 and p.error_px == 0


def test_lab_point_hit_is_inside_the_rectangle():
    def hit(x, y):
        return _lab([[-t, x, y] for t in (30, 20, 10)]).hit

    assert hit(699, 549) and hit(301, 451)
    assert not hit(701, 500)  # right of it
    assert not hit(500, 551)  # below it


def test_lab_point_without_gaze_is_a_miss_with_no_error():
    p = _lab([[-100, 500, 500]])
    assert not p.hit and p.error_px is None and p.sample_distances_px == []


def test_radius_containing_share():
    assert radius_containing(list(range(1, 101)), 0.85) == 85
    assert radius_containing([3, 1, 2], 0.85) == 3
    assert radius_containing([], 0.85) is None


def test_lab_summary():
    near = _lab([[-30, 540, 500], [-20, 540, 500], [-10, 540, 500]])  # 1 cm, hit
    far = _lab([[-30, 500, 620], [-20, 500, 620], [-10, 500, 620]])  # 3 cm, miss
    lost = _lab([])
    s = lab_summary([near, near, far, lost], px_per_cm=40)
    assert s.n_points == 4 and s.n_valid == 3
    assert s.hit_rate == 0.5  # a press without gaze counts as a miss
    assert s.mean_error_cm == pytest.approx(5 / 3)
    assert s.median_error_cm == pytest.approx(1)
    assert s.aoi85_cm == pytest.approx(3)


def test_lab_summary_without_any_gaze():
    s = lab_summary([_lab([])], px_per_cm=40)
    assert s.hit_rate == 0 and s.mean_error_deg is None and s.aoi85_cm is None


def test_stability_matches_textbook_interval():
    # n=5, mean 2, sd 0.5: t(4) = 2.776 -> half width 0.621
    s = stability([1.5, 1.5, 2.0, 2.5, 2.5], target=0.5)
    assert s.mean == pytest.approx(2.0)
    assert s.half_width == pytest.approx(2.776 * 0.5 / math.sqrt(5), abs=0.001)
    assert not s.stable
    # Six runs: t(5) = 2.571 -> 0.525; seven: t(6) = 2.447 -> 0.462.
    assert s.runs_needed == 2


def test_stability_needs_three_runs_even_if_identical():
    assert stability([2.0], target=0.5).half_width is None
    assert stability([2.0], target=0.5).runs_needed == 2
    two = stability([2.0, 2.0], target=0.5)
    assert not two.stable and two.runs_needed == 1
    three = stability([2.0, 2.0, 2.0], target=0.5)
    assert three.stable and three.runs_needed == 0


def test_stability_with_many_runs_uses_normal_limit():
    s = stability([1.0, 3.0] * 100, target=0.5)
    assert s.half_width == pytest.approx(1.96 * 1.0025 / math.sqrt(200), abs=0.001)
