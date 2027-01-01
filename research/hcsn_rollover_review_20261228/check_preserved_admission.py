"""Exercise issued-candidate admission in the actual MovingImplicit editor."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/hcsn/sequential_preserved_edit_20261227"))
from preserved import AtomicEditor, MovingImplicit, Evaluation, rollout, frozen


def fixture(factory):
    operator = MovingImplicit()
    lo, hi = operator.phase.boundary_box
    boundary = lo + .3 * (hi - lo)
    before = np.array([[boundary + .2, .02, boundary]])
    prior = np.array([[.02, .03], [-.01, .01], [.01, -.01], [1.1, -.1]])
    features = np.array([[1., 0., 0.]])
    teacher = prior.copy()
    teacher[0] += [.1, .15]
    editor = factory(operator, prior, preserved_features=np.zeros((1, 3)),
                     feature_version="inputs.v1", evaluator_version="replay-mse.v1")
    pairs = rollout(operator, teacher, features, before[0]).pairs
    candidate = editor.propose(features, before, pairs, feature_version="inputs.v1")
    sequence = np.repeat(features, 8, axis=0)
    retained = np.zeros((8, 3))
    goal = rollout(operator, teacher, sequence, before[0]).pairs

    def evaluate(theta):
        task = rollout(operator, theta, sequence, before[0])
        kept = rollout(operator, theta, retained, before[0])
        return Evaluation(float(np.mean((task.pairs-goal)**2)), kept.states, 16)

    options = dict(features=features, before=before, feature_version="inputs.v1",
                   evaluator_version="replay-mse.v1")
    return editor, candidate, evaluate, options


def changed_candidate(candidate):
    modified = candidate.theta.copy()
    modified[2] += [10., 10.]
    return replace(candidate, theta=frozen(modified))


def run():
    started = time.perf_counter()
    records = []
    editor, candidate, evaluate, options = fixture(AtomicEditor)
    state = editor.state
    def forbidden_evaluation(_):
        raise AssertionError("invalid candidate reached evaluator")
    decision = editor.accept(changed_candidate(candidate), forbidden_evaluation, **options)
    assert not decision.accepted and decision.reason == "unissued_or_replaced_candidate"
    assert editor.state is state
    records.append(dict(name="replacement_rejected_without_replay", passed=True,
                        reason=decision.reason, state_unchanged=True))

    decision = editor.accept(candidate, evaluate, **options)
    assert decision.accepted and editor.state.version == 1
    records.append(dict(name="genuine_candidate_replays_and_commits", passed=True,
                        metrics=dict(decision.metrics)))
    state = editor.state
    decision = editor.accept(candidate, forbidden_evaluation, **options)
    assert not decision.accepted and editor.state is state
    records.append(dict(name="already_consumed_candidate_rejected", passed=True))

    editor, candidate, evaluate, options = fixture(AtomicEditor)
    state = editor.state
    object.__setattr__(candidate, "theta", changed_candidate(candidate).theta)
    decision = editor.accept(candidate, forbidden_evaluation, **options)
    assert not decision.accepted and decision.reason == "issued_candidate_weights_changed"
    assert editor.state is state
    records.append(dict(name="same_object_weight_replacement_rejected", passed=True))

    editor, candidate, evaluate, options = fixture(AtomicEditor)
    state = editor.state
    def interrupted(_):
        raise RuntimeError("replay interrupted")
    try:
        editor.accept(candidate, interrupted, **options)
    except RuntimeError as error:
        assert str(error) == "replay interrupted"
    else:
        raise AssertionError("evaluation exception was swallowed")
    assert editor.state is state
    assert editor.accept(candidate, evaluate, **options).accepted
    records.append(dict(name="failed_replay_preserves_state_and_allows_retry", passed=True))

    editor, candidate, evaluate, options = fixture(AtomicEditor)
    state = editor.state
    editor.discard(candidate)
    assert not editor.accept(candidate, forbidden_evaluation, **options).accepted
    assert editor.state is state
    records.append(dict(name="discarded_candidate_rejected", passed=True))

    paths = [Path(__file__), ROOT / "tools/hcsn/sequential_preserved_edit_20261227/preserved.py",
             ROOT / "tools/hcsn/sequential_preserved_edit_20261227/test_preserved.py"]
    return dict(schema="hepta.hcsn.preserved-admission-review.v1",
        baseline_commit="6f9c1d5adba582098378573a56cee66a112c15ec",
        scope="Synthetic CPU replay of existing MovingImplicit; no dataset, GPU or production owner.",
        python=platform.python_version(), numpy=np.__version__,
        wall_seconds=time.perf_counter()-started, checks=records,
        passed=len(records), total=len(records),
        sources={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, indent=2, allow_nan=False))
