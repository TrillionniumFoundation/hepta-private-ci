"""Read-only check of default serialized cargo test stdout for the three-crate fixture."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

BASE = 'b6e927bd9fcda98b6d2a3ddd32d693dec50e0001c9f58757bcaf4dfd133882e6'
PREFIX = 'cell_journal::tests::temporal::event::matrix::'
CASES = ["perception_representation","memory_memory_read","prediction_predictor","control_value","control_decision","control_planner","control_router","action_action_proposal","verification_evaluator","learning_plasticity","perception_communication","memory_communication","prediction_communication","control_communication","action_communication","verification_communication","learning_communication"]
MODES = ['inference_only','outcome_proposal','online_constrained','batch_candidate']
UNBOUND = PREFIX + 'unsealed_external_edits_refused_before_and_after_reopen'
EXTRA = {PREFIX + c + '::' + m for c in CASES for m in MODES} | {UNBOUND}


def check(ok, name):
    if not ok:
        raise ValueError(name)


def audit(stdout, added):
    # The pre-existing journal process-exit test starts a child harness. Its
    # inline output takes the slot of the parent's "ok", duplicating the
    # separately run child name. Recognize only that exact three-line record.
    parent = 'test journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame ... '
    child = 'test journal::tests::child_process_commit_and_exit ... ok'
    nested = parent + '\nrunning 1 test\n' + child
    source = stdout.decode()
    check(source.count(nested) == 1 and source.count(child) == 2, 'process-exit record')
    lines = source.replace(nested, parent + 'ok').splitlines()
    expected = [354 + added, 0, 4, 4, 1, 7, 3]
    sizes = []
    reports = []
    for line in lines:
        if not line.strip():
            continue
        m = re.fullmatch(r'running (\d+) tests?', line)
        if m:
            check(len(sizes) == len(reports), 'nested harness')
            sizes.append(int(m[1]))
            group = []
            continue
        m = re.fullmatch(r'test (\S+) \.\.\. ok', line)
        if m:
            check(len(sizes) == len(reports) + 1, 'orphan test')
            group.append(m[1])
            continue
        m = re.fullmatch(r'test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s', line)
        check(m and len(sizes) == len(reports) + 1, 'unexpected line')
        check(sizes[-1] == int(m[1]) == len(group) == len(set(group)), 'incomplete group')
        reports.append(set(group))
    check(sizes == expected and len(reports) == len(expected), 'binary sizes')
    return reports


def score(old, new):
    check(sha256(old).hexdigest() == BASE, 'baseline')
    check(len(EXTRA) == 69 and len(set(CASES)) == 17, 'matrix')
    a, b = audit(old, 0), audit(new, 69)
    check(a[1:] == b[1:] and a[0].isdisjoint(EXTRA) and b[0] == a[0] | EXTRA, 'test identities')
    return dict(baseline_sha256=BASE, new_sha256=sha256(new).hexdigest(),
                baseline_passes=sum(map(len, a)), current_passes=sum(map(len,b)),
                binary_sizes=[len(group) for group in b],
                nested_process_exit_parent_resolved=True, unsealed_test=UNBOUND,
                cases={c: MODES for c in CASES}, role_mode_tests=68,
                editor_invocations_expected_by_assertions=102,
                observed_per_invocation_trace=False, parent_adoption=False,
                production_qualification=False, generalization_claim=False)


if __name__ == '__main__':
    old, new = (Path(p).read_bytes() for p in sys.argv[1:])
    print(json.dumps(score(old, new), indent=2, sort_keys=True))
