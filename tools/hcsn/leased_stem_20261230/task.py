"""Declared receipt-memory task, authored weights and an exact-state baseline.

Coordinate zero is an already observed receipt: success +1, failure -1, or no
receipt 0. Other coordinates are nuisance events, not raw pixels or language.
Terminal inputs are identical across labels. No device actions are issued.
"""
import numpy as np

from ..direct_stem_20261227.program import dct_basis
from .model import Stem
from .owner import Evaluation

ACTION_ROWS = slice(20, 24)


def authored_seed(backend="numpy"):
    base = Stem.direct(backend=backend)
    core = {k: v.copy() for k, v in base.core.items()}
    c = base.config
    coordinate = dct_basis(c.width)[:, 0]
    # Opposite receipt channels share their clock; other weights retain the
    # upstream direct assignment. No examples are used in this constructor.
    for layer in range(c.layers):
        p = f"blocks.{layer}."
        core[p+"drive.weight"][0] = .25*coordinate
        core[p+"drive.weight"][1] = -.25*coordinate
        core[p+"drive.bias"][:2] = 0.
        core[p+"time.weight"][:2] = 0.
        core[p+"time.bias"][:2] = 1.
    w = base.readout.copy()
    w[ACTION_ROWS] = 0.
    # ACT scores: retry, done, abstain, unused.
    w[20, c.width:c.width+2] = [-1., 1.]
    w[21, c.width:c.width+2] = [1., -1.]
    w[22, -1] = .05
    w[23, -1] = -1.
    return Stem(c, core, w, base.rates, base.memory_weights, backend=backend,
                contract="typed-receipt-memory-v1;other-six-families-numeric-v1")


def candidate_from_knowledge(parent, threshold=.005):
    """Direct F32 threshold replacement; every other parameter byte is retained."""
    if not np.isfinite(threshold) or not 0 < threshold < .05:
        raise ValueError("threshold outside the declared revision range")
    w = parent.readout.copy()
    w[22, -1] = threshold
    return parent.replace_readout(w)


def candidate_with_exact_memory(parent):
    """An explicit factual register changes the core contract and needs replay.

    This is authored state-machine knowledge, not learned perception. The four
    ACT rows read exact status and missingness; the continuous stem still runs.
    """
    w = parent.readout.copy()
    w[ACTION_ROWS] = 0.
    w[20, -3], w[21, -3], w[22, -2], w[23, -1] = -1., 1., .5, -1.
    return Stem(parent.config, parent.core, w, parent.rates, parent.memory_weights,
                encoder=parent.encoder, backend=parent.backend, parent=parent.identity,
                contract=parent.contract, exact_receipt=True)


def episode(seed, sign, gap, *, conflict=False):
    rng = np.random.default_rng(seed)
    events = []
    labels = [sign] if not conflict else [sign, -sign]
    for receipt in labels:
        x = rng.uniform(-.15, .15, 32)
        x[0] = receipt
        events.append((x, float(rng.uniform(.5, 1.5))))
    for _ in range(gap):
        x = rng.uniform(-.15, .15, 32)
        x[0] = 0.
        events.append((x, float(rng.uniform(.02, 2.))))
    events.append((np.zeros(32), .5))
    target = 2 if sign == 0 else (1 if labels[-1] == 1 else 0)
    return events, target


def run_episode(model, events, *, native=None):
    state, outputs, features = None, [], []
    for x, elapsed in events:
        values, state, key = model.step(x, state, elapsed=elapsed, native=native)
        outputs.append(values)
        features.append(key)
    return int(np.argmax(outputs[-1][ACTION_ROWS])), np.asarray(outputs), state, np.asarray(features)


def panel(seed, count, gaps, *, conflict=False):
    return [episode(seed+i, (-1, 0, 1)[i % 3], gaps[(i//3) % len(gaps)], conflict=conflict)
            for i in range(count)]


def exact_baseline(events):
    """Execute the independent, two-bit last-receipt state machine."""
    last = 0
    for inputs, _ in events:
        if inputs[0] != 0:
            last = int(inputs[0])
    return 2 if last == 0 else (1 if last == 1 else 0)


def evaluate(parent, candidate, cases, *, native=None):
    wrong_before, wrong_after, lost = 0, 0, 0
    retained, history_cases, baseline_correct = 0., 0, 0
    for events, target in cases:
        a, ao, _, _ = run_episode(parent, events, native=native)
        b, bo, _, _ = run_episode(candidate, events, native=native)
        wrong_before += a != target
        wrong_after += b != target
        lost += a == target and b != target
        columns = list(range(20))+list(range(24, 28))
        retained = max(retained, float(np.max(abs(ao[:, columns]-bo[:, columns]))))
        history_cases += int(target != 2)
        baseline_correct += exact_baseline(events) == target
    result = dict(cases=len(cases), correct_before=len(cases)-wrong_before,
                  correct_after=len(cases)-wrong_after, lost_old_correct=int(lost),
                  other_head_max_error=retained, exact_finite_state_baseline=int(baseline_correct),
                  identical_terminal_inputs=True, nontrivial_history_cases=history_cases)
    gate = Evaluation(wrong_before/len(cases), wrong_after/len(cases),
                      max(retained, float(lost)), len(cases),
                      "typed-receipt-memory-independent-episodes-v1")
    return result, gate
