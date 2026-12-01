from itertools import groupby

import pytest
from pydantic import ValidationError

from backend.app.config import ROOT_DIR
from backend.app.design import constrained_order, order_satisfies
from backend.app.stimuli import Stimulus, aoi_of, load_stimulus_set, point_in_polygon


def make(i, dog, state, pred):
    return Stimulus(id=f"s{i}", file=f"images/s{i}.png", dog_id=dog, true_state=state, model_prediction=pred)


def realistic_set():
    # 10 dogs x 2 states x 2 frames, ~20% model errors: like the planned 40.
    out, i = [], 0
    for d in range(10):
        for state in ("positive", "negative"):
            for k in range(2):
                wrong = (d + k) % 5 == 0
                pred = state if not wrong else ("negative" if state == "positive" else "positive")
                out.append(make(i, f"dog{d}", state, pred))
                i += 1
    return out


def test_order_is_permutation_and_satisfies_constraints():
    stim = realistic_set()
    by_id = {s.id: s for s in stim}
    for seed in range(50):
        order, ok = constrained_order(stim, seed)
        assert ok
        assert sorted(order) == sorted(by_id)
        assert order_satisfies(by_id, order)


def test_balanced_set_keeps_run_limit_of_three():
    stim = [make(i, f"dog{i % 10}", ("positive", "negative")[i % 2], ("positive", "negative")[(i // 2) % 2])
            for i in range(40)]
    by_id = {s.id: s for s in stim}
    order, ok = constrained_order(stim, 3)
    assert ok
    for key in ("model_correct", "true_state"):
        values = [getattr(by_id[sid], key) for sid in order]
        assert max(len(list(g)) for _, g in groupby(values)) <= 3


def test_order_is_reproducible_and_varies_by_seed():
    stim = realistic_set()
    assert constrained_order(stim, 7) == constrained_order(stim, 7)
    assert constrained_order(stim, 7)[0] != constrained_order(stim, 8)[0]


def test_impossible_constraints_fall_back():
    stim = [make(i, "same_dog", "positive", "positive") for i in range(5)]
    order, ok = constrained_order(stim, 1, attempts=20)
    assert not ok and sorted(order) == sorted(s.id for s in stim)


def test_point_in_polygon():
    square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    assert point_in_polygon(0.5, 0.5, square)
    assert not point_in_polygon(1.5, 0.5, square)


def test_placeholder_manifest_loads_and_is_balanced():
    stim_set = load_stimulus_set(ROOT_DIR / "stimuli")
    assert stim_set.placeholder
    cells = {(s.true_state, s.model_correct) for s in stim_set.stimuli}
    assert len(cells) == 4
    s = stim_set.stimuli[0]
    assert aoi_of(s, 0.5, 0.43) == "eyes"
    assert aoi_of(s, 0.15, 0.3) == "ears"
    assert aoi_of(s, 0.5, 0.95) is None


@pytest.mark.parametrize("bad", ["../secret.png", "/etc/passwd", "other/x.png"])
def test_stimulus_file_must_stay_in_images(bad):
    with pytest.raises(ValidationError):
        Stimulus(id="x", file=bad, dog_id="d", true_state="positive", model_prediction="positive")


def test_unknown_aoi_rejected():
    with pytest.raises(ValidationError):
        Stimulus(id="x", file="images/x.png", dog_id="d", true_state="positive",
                 model_prediction="positive", model_aoi_attention={"tail": 1.0})
