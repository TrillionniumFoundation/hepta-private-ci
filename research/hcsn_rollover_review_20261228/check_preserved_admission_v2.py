"""Replay callback-time candidate changes in the actual preserved editor.

This checks the issued-candidate API contract, not arbitrary Python memory writes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import time

import numpy as np

from check_preserved_admission import ROOT, fixture
from preserved import AtomicEditor, frozen, source_manifest


def run(expect):
    started = time.perf_counter()
    sources = {str(Path(__file__).relative_to(ROOT)):
               hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    sources.update({"tools/hcsn/" + name: digest for name, digest in source_manifest()})
    helper = Path(__file__).with_name("check_preserved_admission.py")
    sources[str(helper.relative_to(ROOT))] = hashlib.sha256(helper.read_bytes()).hexdigest()
    records = []
    for change, at_call in (("theta", 1), ("theta", 2), ("discard", 2)):
        editor, candidate, real_evaluate, options = fixture(AtomicEditor)
        state, issued_theta = editor.state, candidate.theta
        changed = issued_theta.copy()
        changed[2] += [10., 10.]
        changed = frozen(changed)
        evaluated = []

        def evaluate(theta):
            evaluated.append(theta)
            result = real_evaluate(theta)
            if len(evaluated) == at_call:
                if change == "theta":
                    object.__setattr__(candidate, "theta", changed)
                else:
                    editor.discard(candidate)
            return result

        decision = editor.accept(candidate, evaluate, **options)
        if expect == "vulnerable":
            assert decision.accepted and editor.state.version == state.version + 1
            if change == "theta":
                assert editor.state.theta is changed
                assert np.linalg.norm(editor.state.theta - state.theta) > 1.
        else:
            assert not decision.accepted
            assert decision.reason == "issued_candidate_changed_during_evaluation"
            assert editor.state is state
            assert len(evaluated) == at_call
            if len(evaluated) == 2:
                assert evaluated[1] is issued_theta
        records.append(dict(name=f"{change}_during_evaluator_call_{at_call}",
            expected_behavior_verified=True, accepted=decision.accepted,
            reason=decision.reason, evaluator_calls=len(evaluated),
            state_unchanged=editor.state is state,
            issued_update_norm=float(np.linalg.norm(issued_theta-state.theta)),
            actual_committed_update_norm=float(np.linalg.norm(editor.state.theta-state.theta)),
            issued_trust_radius=1.,
            second_replay_used_issued_theta=(evaluated[1] is issued_theta
                                            if len(evaluated) > 1 else None),
            metrics=dict(decision.metrics)))

    editor, candidate, real_evaluate, options = fixture(AtomicEditor)
    issued_theta = candidate.theta
    decision = editor.accept(candidate, real_evaluate, **options)
    assert decision.accepted and editor.state.theta is issued_theta
    records.append(dict(name="unmodified_candidate_commits_exact_checked_snapshot",
                        expected_behavior_verified=True, accepted=True,
                        metrics=dict(decision.metrics)))
    return dict(schema="hepta.hcsn.preserved-admission-callback-review.v2",
        expected_implementation=expect,
        checkout_base_commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        scope="Real synthetic MovingImplicit replay; candidate field replacement and public discard only.",
        python=platform.python_version(), numpy=np.__version__, sources=sources,
        checks=records, passed=len(records), total=len(records),
        wall_seconds=time.perf_counter()-started)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect", choices=("vulnerable", "fixed"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = run(args.expect)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: report[key] for key in
                      ("expected_implementation", "passed", "total", "checks")}, indent=2))
