"""Refine only frozen original abstentions; original results never change."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import time

for key in ('BLIS_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import numpy as np
from dual_guard import decide_dual
from replay import DATA_SHA, BASELINE_SHA, HERE, digest, load_inputs
from residual_guard import Decision, IntegerRidgeState

CLOCK = time.process_time_ns
NUMERICAL_ERRORS = (ValueError, np.linalg.LinAlgError, FloatingPointError, OverflowError)


def refine_selected(state, rows, profile, solver, old_proposals, costs):
    started = CLOCK()
    gram, rhs = state.moments()
    try:
        candidate = solver(gram.astype(np.float64), rhs.astype(np.float64))
    except NUMERICAL_ERRORS as error:
        costs['float_fallback'] += CLOCK() - started
        return [(Decision(None, int(p), 'primal_proposal_rejected:' + type(error).__name__), False)
                for p in old_proposals]
    after_solve = CLOCK()
    costs['float_fallback'] += after_solve - started
    try:
        initial = state.witness(candidate, profile).decide(rows)
    except NUMERICAL_ERRORS as error:
        costs['original_refusal_reproduction'] += CLOCK() - after_solve
        return [(Decision(None, int(p), 'primal_proposal_rejected:' + type(error).__name__), False)
                for p in old_proposals]
    costs['original_refusal_reproduction'] += CLOCK() - after_solve
    if any(decision.action is not None for decision in initial):
        return [(Decision(None, d.proposed, 'original_refusal_not_reproduced'), False) for d in initial]
    before_dual = CLOCK()
    try:
        refined = decide_dual(state, candidate, rows, profile, solver)
    except NUMERICAL_ERRORS as error:
        refined = [Decision(None, d.proposed, 'dual_proposal_rejected:' + type(error).__name__) for d in initial]
    costs['dual_refinement'] += CLOCK() - before_dual
    assert all(before.proposed == after.proposed for before, after in zip(initial, refined))
    return [(decision, True) for decision in refined]


def run(args):
    original_file = args.original / 'results.json'
    original = json.loads(original_file.read_text())
    if set(original['widths']) != {'1', '8', '64', '256'} or any(
            set(v['profiles']) != {'binary64_exact', 'q24_exact'} for v in original['widths'].values()):
        raise ValueError('complete original eight-combination result required')
    assert original['metadata']['source_sha256'] == digest(HERE / 'residual_guard.py')
    assert original['metadata']['runner_sha256'] == digest(HERE / 'replay.py')
    tests = json.loads((HERE / 'dual_test_results.json').read_text())
    assert tests['false_certificates'] == 0
    assert tests['dual_source_sha256'] == digest(HERE / 'dual_guard.py')
    assert tests['protocol_sha256'] == digest(HERE / 'POSTHOC_PROTOCOL.md')
    xi, labels, baseline = load_inputs(args.data, args.baseline)
    started, wall_started = CLOCK(), time.perf_counter_ns()
    costs = Counter()
    report = dict(metadata=dict(dataset_sha256=DATA_SHA, baseline_sha256=BASELINE_SHA,
                               original_results_sha256=digest(original_file),
                               source_sha256=digest(HERE / 'dual_guard.py'), runner_sha256=digest(__file__),
                               protocol_sha256=digest(HERE / 'POSTHOC_PROTOCOL.md'),
                               selection='all original abstentions; adaptive development selection',
                               candidate='same-profile Cholesky fallback from independently reconstructed integer moments',
                               repeats=1, scope='numerical certificate coverage only'), widths={}, cases=[])
    for width in (1, 8, 64, 256):
        events = list(baseline['stream'](width))
        report['widths'][str(width)] = {}
        for profile in ('binary64_exact', 'q24_exact'):
            recorded = original['widths'][str(width)]['profiles'][profile]
            selected_count = recorded['abstained_rows']
            selected = np.zeros((2, len(xi)), dtype=bool)
            for phase in (0, 1):
                selected[phase, recorded['abstention_ids'][phase]] = True
            assert int(selected.sum()) == selected_count
            with np.load(args.original / f'predictions-{width}-{profile}.npz', allow_pickle=False) as old:
                old_status, old_proposed, old_float = old['statuses'], old['proposals'], old['float_resolve']
            np.testing.assert_array_equal(selected, old_status == 0)
            summary = dict(original_refusals=selected_count, attempted=0,
                           original_refusals_reproduced=0, additionally_certified=0, still_unresolved=0,
                           candidate_changes_from_recorded_proposal=0,
                           certified_disagreements_with_float_diagnostic=0)
            report['widths'][str(width)][profile] = summary
            if not selected_count:
                continue
            alive = np.zeros(len(xi), dtype=bool)
            for position, (sign, ids, _) in enumerate(events):
                phase = int(sign < 0)
                if sign < 0:
                    alive[ids] = False
                probe_ids = ids[selected[phase, ids]]
                if len(probe_ids):
                    began = CLOCK()
                    live_ids = np.flatnonzero(alive)
                    state = IntegerRidgeState(62, 27, 16)
                    if len(live_ids):
                        state.add(live_ids, xi[live_ids], labels[live_ids])
                    costs['state_reconstruction'] += CLOCK() - began
                    refined = refine_selected(state, xi[probe_ids], profile, baseline['solve'],
                                              old_proposed[phase, probe_ids], costs)
                    for row_id, (decision, reproduced) in zip(probe_ids, refined):
                        row_id = int(row_id)
                        summary['attempted'] += 1
                        summary['original_refusals_reproduced'] += int(reproduced)
                        summary['candidate_changes_from_recorded_proposal'] += int(decision.proposed != old_proposed[phase, row_id])
                        success = decision.action is not None
                        summary['additionally_certified' if success else 'still_unresolved'] += 1
                        summary['certified_disagreements_with_float_diagnostic'] += int(success and decision.action != old_float[phase, row_id])
                        report['cases'].append(dict(width=width, profile=profile, phase='add' if phase == 0 else 'remove',
                                                    row_id=row_id, original_event=position, live_rows=len(live_ids),
                                                    original_proposal=int(old_proposed[phase, row_id]),
                                                    refined_proposal=decision.proposed, action=decision.action,
                                                    original_refusal_reproduced=reproduced,
                                                    reason=decision.reason, float_diagnostic=int(old_float[phase, row_id])))
                if sign > 0:
                    alive[ids] = True
            assert summary['attempted'] == selected_count
            print(json.dumps(dict(width=width, profile=profile, **summary)), flush=True)
    report['cpu_ns'] = CLOCK() - started
    report['wall_ns'] = time.perf_counter_ns() - wall_started
    report['cost_ns'] = dict(costs)
    report['other_cpu_ns'] = report['cpu_ns'] - sum(costs.values())
    for key in ('original_refusals', 'additionally_certified', 'still_unresolved'):
        report[key] = sum(c[key] for profiles in report['widths'].values() for c in profiles.values())
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(original_refusals=report['original_refusals'], additionally_certified=report['additionally_certified'],
                          still_unresolved=report['still_unresolved'], cpu_seconds=report['cpu_ns'] / 1e9,
                          dual_refinement_seconds=costs['dual_refinement'] / 1e9)), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=HERE / 'inputs' / 'cases.npz')
    parser.add_argument('--baseline', type=Path, default=HERE / 'inherited' / 'r15_replay.py')
    parser.add_argument('--original', type=Path, default=HERE / 'results')
    parser.add_argument('--output', type=Path, default=HERE / 'posthoc_results.json')
    run(parser.parse_args())


if __name__ == '__main__':
    main()
