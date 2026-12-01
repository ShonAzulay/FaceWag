"""Per-participant stimulus order.

Each participant gets an independent random order (seeded and stored, so it
can be reproduced) that satisfies sequence constraints:

* the same dog is never shown on two consecutive trials;
* no more than ``max_run`` consecutive trials share the same true state;
* no more than ``max_run`` consecutive trials share the same model outcome.

When a factor is unbalanced (e.g. the model is right on 80% of frames) a run
limit of 3 can be impossible, so the limit for that factor is raised to the
smallest feasible value: ceil(n_majority / (n_minority + 1)).

These constraints prevent participants from guessing from runs and keep the
four state x model-outcome cells spread across the session, so fatigue and
learning effects do not fall on one cell.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Sequence

from .stimuli import Stimulus


def _state(s: Stimulus):
    return s.true_state


def _outcome(s: Stimulus):
    return s.model_correct


def feasible_run(stimuli: Sequence[Stimulus], key, max_run: int) -> int:
    counts = Counter(key(s) for s in stimuli)
    if len(counts) < 2:
        return len(stimuli)  # only one level: the constraint cannot apply
    major, minor = max(counts.values()), min(counts.values())
    return max(max_run, math.ceil(major / (minor + 1)))


def _run_ok(seq: Sequence[Stimulus], key, max_run: int) -> bool:
    if len(seq) <= max_run:
        return True
    tail = seq[-(max_run + 1):]
    first = key(tail[0])
    return any(key(s) != first for s in tail[1:])


def _valid_append(seq: list[Stimulus], cand: Stimulus, runs: tuple[int, int]) -> bool:
    if seq and seq[-1].dog_id == cand.dog_id:
        return False
    trial = [*seq, cand]
    return _run_ok(trial, _state, runs[0]) and _run_ok(trial, _outcome, runs[1])


def constrained_order(
    stimuli: Sequence[Stimulus], seed: int, max_run: int = 3, attempts: int = 2000
) -> tuple[list[str], bool]:
    """Return (ordered ids, constraints_satisfied).

    Uses randomized greedy construction with restarts. If no valid order is
    found (e.g. a set dominated by one dog), falls back to a plain shuffle and
    reports ``False`` so the caller can log it.
    """
    rng = random.Random(seed)
    items = list(stimuli)
    runs = (feasible_run(items, _state, max_run), feasible_run(items, _outcome, max_run))
    for _ in range(attempts):
        pool = items[:]
        rng.shuffle(pool)
        seq: list[Stimulus] = []
        while pool:
            for i, cand in enumerate(pool):
                if _valid_append(seq, cand, runs):
                    seq.append(pool.pop(i))
                    break
            else:
                break
        if not pool:
            return [s.id for s in seq], True
    rng.shuffle(items)
    return [s.id for s in items], False


def order_satisfies(stimuli_by_id: dict[str, Stimulus], order: Sequence[str], max_run: int = 3) -> bool:
    items = list(stimuli_by_id.values())
    runs = (feasible_run(items, _state, max_run), feasible_run(items, _outcome, max_run))
    seq: list[Stimulus] = []
    for sid in order:
        cand = stimuli_by_id[sid]
        if not _valid_append(seq, cand, runs):
            return False
        seq.append(cand)
    return True
