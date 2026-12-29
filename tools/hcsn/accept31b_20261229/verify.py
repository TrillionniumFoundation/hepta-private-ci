"""Independently count Rust tests. Accept both observed child-harness renderings."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

PARENT = 'journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame'
CHILD = 'journal::tests::child_process_commit_and_exit'
PREFIX = 'cell_journal::tests::temporal::event::matrix::'
NO_SEAL = PREFIX + 'unsealed_external_edits_refused_before_and_after_reopen'
NAMES = ["perception_representation","memory_memory_read","prediction_predictor","control_value","control_decision","control_planner","control_router","action_action_proposal","verification_evaluator","learning_plasticity","perception_communication","memory_communication","prediction_communication","control_communication","action_communication","verification_communication","learning_communication"]
MODES = ['inference_only', 'outcome_proposal', 'online_constrained', 'batch_candidate']
BASELINE = 'b6e927bd9fcda98b6d2a3ddd32d693dec50e0001c9f58757bcaf4dfd133882e6'


def need(ok, what):
    if not ok:
        raise ValueError(what)


def parse(output, added):
    lines = [s for s in output.decode().splitlines() if s]
    cursor = 0
    nested = None
    groups = []

    def read():
        nonlocal cursor
        need(cursor < len(lines), 'incomplete report')
        cursor += 1
        return lines[cursor - 1]

    for section, count in enumerate([354 + added, 0, 4, 4, 1, 7, 3]):
        need(read() == 'running ' + str(count) + (' test' if count == 1 else ' tests'), 'group header')
        cases = []
        for _ in range(count):
            s = read()
            if s == 'test ' + PARENT + ' ... ':
                need(section == 0 and nested is None and read() == 'running 1 test', 'nested header')
                end = read()
                need(end in ('ok', 'test ' + CHILD + ' ... ok'), 'nested completion')
                nested = 'parent_ok' if end == 'ok' else 'child_name_and_ok'
                cases.append(PARENT)
            else:
                m = re.fullmatch(r'test (\S+) \.\.\. ok', s)
                need(m, 'case disposition')
                cases.append(m[1])
        m = re.fullmatch(r'test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in (?:0|[1-9]\d*)\.\d+s', read())
        need(m and int(m[1]) == len(set(cases)) == count, 'group disposition')
        groups.append(set(cases))
    need(nested and CHILD in groups[0] and cursor == len(lines), 'outer child or trailing content')
    return groups, nested


def verify(old, new):
    need(sha256(old).hexdigest() == BASELINE, 'baseline identity')
    a, layout_a = parse(old, 0)
    b, layout_b = parse(new, 69)
    cases = {PREFIX + n + '::' + m for n in NAMES for m in MODES}
    need(len(cases) == 68 and a[0].isdisjoint(cases | {NO_SEAL}), 'fixture enumeration')
    need(a[1:] == b[1:] and b[0] == a[0] | cases | {NO_SEAL}, 'test identity')
    return dict(reference_sha256=BASELINE, stdout_sha256=sha256(new).hexdigest(),
                nested_reference_layout=layout_a, nested_result_layout=layout_b,
                reference_count=sum(map(len, a)), passed_count=sum(map(len, b)),
                binary_sizes=[len(group) for group in b], original_tests_preserved=True,
                role_mode_count=len(cases), unsealed_case=NO_SEAL,
                eligible_proposal_combinations=51, inference_only_combinations=17,
                injected_role_mode_tests=sorted(cases),
                editor_calls_derived_from_passing_assertions=102, per_call_trace=False,
                production_qualification=False, adopted=False, generalization_claim=False)


def reject_mutations(old, new):
    suffix = b'inference_only ... ok'
    variants = [
        new.replace(suffix, b'inference_only ... failed', 1),
        new.replace(suffix, b'outcome_proposal ... ok', 1),
        new.replace(suffix, b'other_role ... ok', 1),
        new.replace(b'0 ignored', b'1 ignored', 1),
        new.replace(b'423 passed', b'422 passed', 1),
        new.replace(b'running 1 test\n', b'', 1),
        new.replace(NO_SEAL.encode(), b'missing_unsealed_guard', 1),
        new.replace((PARENT + ' ... ').encode(), b'unrelated ... ', 1),
        new.replace(b'running 1 test\n', b'running 1 test\nfailed\n', 1),
        new.replace(b'0 filtered out', b'1 filtered out', 1),
        new + b'test injected ... ok\n',
    ]
    for sample in variants:
        try:
            verify(old, sample)
        except ValueError:
            continue
        raise ValueError('accepted mutation')
    return len(variants)


def score(old, new):
    report = verify(old, new)
    report['malformed_log_refusals'] = reject_mutations(old, new)
    return report


if __name__ == '__main__':
    old, new = (Path(p).read_bytes() for p in sys.argv[1:])
    print(json.dumps(score(old, new), indent=2, sort_keys=True))
