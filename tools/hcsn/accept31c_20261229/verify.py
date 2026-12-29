"""Audit all U31B/C harness names and exact, per-call U31C diagnostic counters."""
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
BASELINE = '9beac1342f095784cf6caa9211c5377bb35fd1f82d27559ebed7721091429e55'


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



def expectations():
    cases = {f'binding-{i}-{j}': ('deny' if not j else 'candidate') for i in range(17) for j in range(4)}
    for key, n in [('claim',6), ('request',17), ('old-seal',3), ('owner',3)]:
        cases.update({f'{key}-{i}':'deny' for i in range(n)})
    cases.update({'corrupt-data':'deny', 'divergent-predecessor':'deny', 'advanced-owner':'deny',
                  'invalid-parent':'bad_parent', 'over-budget':'cost', 'unchanged':'no_update'})
    return cases


def count_calls(raw):
    counters = {
        'deny':[0,0,0,0,0,0],
        'no_update':[1,0,0,0,0,0],
        'bad_parent':[1,1,1,0,0,0],
        'cost':[1,1,1,1,0,0],
        'candidate':[1,1,1,1,1,1],
    }
    schema = ['learner','file_reads','parent_load','child_starts','detached','fixture_writes']
    wanted = expectations()
    got = {}
    for line in raw.decode().splitlines():
        fields = line.split(',')
        need(len(fields) == 9 and fields[0] == 'HCSN31C', 'call shape')
        key, kind = fields[1:3]
        need(key not in got and wanted.get(key) == kind and kind in counters, 'call identity')
        need(fields[3:] == [str(n) for n in counters[kind]], 'call mismatch')
        got[key] = list(map(int, fields[3:]))
    need(set(wanted) == set(got) and len(got) == 103, 'call completeness')
    sums = dict(zip(schema, map(sum, zip(*got.values()))))
    need(list(sums.values()) == [54,53,53,52,51,51], 'counter totals')
    modes = {mode:dict(zip(schema, map(sum, zip(*(got[f'binding-{i}-{j}'] for i in range(17))))))
             for j, mode in enumerate(MODES)}
    return {'schema':schema, 'raw_sha256':sha256(raw).hexdigest(), 'calls':len(got), 'totals':sums,
            'binding_only':modes,'denial_count':sum(k=='deny' for k in wanted.values())}


def audit(base, new, rows):
    need(sha256(base).hexdigest() == BASELINE, 'baseline log')
    a, layout1 = parse(base,69)
    b, layout2 = parse(new,74)
    new_names = {PREFIX + 'guarded::' + case for case in [
        'bound_policy_68_call_receipts_across_reopen',
        'policy_request_and_owner_mismatches_never_open_parent',
        'a_new_commit_invalidates_the_same_frontier_ticket',
        'post_dispatch_cost_and_input_guards_do_not_publish',
    ]} | {'hcsn_role_editor::checks::receipt_and_payload_fail_closed_after_substitution'}
    need(a[0].isdisjoint(new_names) and b[0] == a[0] | new_names and a[1:] == b[1:], 'name preservation')
    need(NO_SEAL in b[0] and all(PREFIX+n+'::'+m in b[0] for n in NAMES for m in MODES), 'U31B')
    counts = count_calls(rows)
    return dict(baseline=BASELINE, stdout=sha256(new).hexdigest(), counts=counts,
                layout_before=layout1, layout_after=layout2, additions=sorted(new_names),
                baseline_passes=sum(map(len,a)), test_passes=sum(map(len,b)),
                legacy_unbound_api_changed=False, production_qualification=False,
                automatic_adoption=False, speech_readout_tested=False)


def score(before, current, rows):
    result = audit(before, current, rows)
    trials = [(current.replace(k,v,1),rows) for k,v in [
        (b'428 passed',b'427 passed'), (b'0 ignored',b'1 ignored'),
        (b'0 filtered out',b'1 filtered out'), (NO_SEAL.encode(),b'lost'),
        (b'bound_policy_68_call_receipts',b'lost'),
        (b'a_new_commit_invalidates',b'lost')]]
    trials += [(current,rows.replace(k,v,1)) for k,v in [
        (b'candidate,1,1,1,1,1,1',b'candidate,1,1,1,1,1,0'),
        (b'deny,0,0,0,0,0,0',b'deny,0,1,1,0,0,0'),
        (b'bad_parent,1,1,1,0,0,0',b'bad_parent,1,1,1,1,0,0'),
        (b'cost,1,1,1,1,0,0',b'cost,1,1,1,1,1,1'),
        (b'binding-0-1',b'binding-0-2'), (b'old-seal-1',b'wrong')]]
    trials += [(current, rows.split(b'\n',1)[1]), (current,rows+rows)]
    for new, calls in trials:
        try:
            audit(before,new,calls)
        except ValueError:
            continue
        raise ValueError('accepted mutation')
    result['rejected_mutations'] = len(trials)
    return result


if __name__ == '__main__':
    args = [Path(p).read_bytes() for p in sys.argv[1:]]
    print(json.dumps(score(*args), indent=2, sort_keys=True))
