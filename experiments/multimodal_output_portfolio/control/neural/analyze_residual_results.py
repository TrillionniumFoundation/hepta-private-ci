#!/usr/bin/env python3
"""Read-only audit of ad5069 artifacts. No torch, fitting, or test construction."""
import argparse
import hashlib
import itertools
import json
import math
import random
import statistics
from collections import Counter
from pathlib import Path

SOURCE_SHA = 'ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e'
BASE_SHA = '9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804'
BASE_RESULT_SHA = '4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138'
BASE_MANIFEST_SHA = '520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d'
SEEDS, MODES, ARMS = (11, 23, 37), ('hepta', 'ordinary'), ('latest', 'initial_only')
METHODS = ('none', 'equal', 'fixed', 'causal')
PAIRS = list(itertools.product(range(4), repeat=2))
PATHS = [()] + [(i,) for i in range(4)] + PAIRS
B, INITIAL, A, C, KAPPA = 25184, 10368, [3504, 3504, 3600, 5328], 2080, .01 / 18336
METER_KEYS = ('forward_dense_macs', 'training_dense_macs', 'linear_calls',
              'grad_enabled_forward_dense_macs', 'combined_dense_contractions')
TOL = 2e-7  # Evaluation values and means were computed in float32 on CUDA.


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stat(values):
    return dict(values=values, mean=statistics.mean(values),
                sd=statistics.stdev(values) if len(values) > 1 else 0,
                positive=sum(v > 0 for v in values), negative=sum(v < 0 for v in values),
                zero=sum(v == 0 for v in values), minimum=min(values), maximum=max(values))


class Audit:
    def __init__(self):
        self.checked, self.failed, self.details = Counter(), Counter(), []

    def check(self, category, condition, location, observed=None, expected=None):
        self.checked[category] += 1
        if not condition:
            self.failed[category] += 1
            if len(self.details) < 100:
                self.details.append(dict(category=category, location=location,
                                         observed=observed, expected=expected))
        return bool(condition)

    def equal(self, category, actual, expected, location):
        return self.check(category, actual == expected, location, actual, expected)

    def close(self, category, actual, expected, location, tolerance=TOL):
        return self.check(category, math.isfinite(actual) and abs(actual - expected) <= tolerance,
                          location, actual, expected)


def expected_meter(forward, calls, training=0, grad=0):
    return dict(forward_dense_macs=forward, training_dense_macs=training, linear_calls=calls,
                grad_enabled_forward_dense_macs=grad,
                combined_dense_contractions=forward + training - grad)


def meter_check(audit, phase, expected, location):
    for name in METER_KEYS:
        audit.equal('dense_accounting', phase[name], expected[name], location + '/' + name)
    if 'seconds' in phase:
        audit.check('timing', math.isfinite(phase['seconds']) and phase['seconds'] >= 0, location)


def schedule(seed):
    rng, value = random.Random(seed + 70000), []
    for _ in range(16):
        block = list(PAIRS)
        rng.shuffle(block)
        value.extend(block)
    return value


def residual_training_meter(paths, arm):
    forward = grad = training = 0
    for m, n in paths:
        forward += 64 * (INITIAL + A[m] + A[n])
        grad += 64 * (A[m] + A[n])
        # First action: frozen cs has no input gradient; trainable delta adds
        # one contraction. These cancel. Second drive may receive state grads.
        extra = 1152 * (arm == 'latest' or m == n) + 144 * (m == n)
        training += 64 * (2 * (A[m] + A[n]) + extra)
    return expected_meter(forward, 36 * len(paths), training, grad)


def trace_cost(trace, method):
    return INITIAL + sum(A[j] for j in trace if j >= 0) + (
        C * (1 if trace[0] == -1 else 2) if method == 'causal' else 0)


def linear_calls(traces, method):
    calls = 18
    for depth in range(2):
        if method == 'causal' and (depth == 0 or any(t[0] >= 0 for t in traces)):
            calls += 2
        calls += 9 * len({t[depth] for t in traces if t[depth] >= 0})
    return calls


def evaluation_check(audit, entry, method, fixed, location):
    fields = ('trace', 'per_example_utility', 'per_example_net', 'per_example_macs')
    if not audit.check('evaluation_shape', all(len(entry[k]) == 256 for k in fields), location):
        return
    for i, (trace, u, net, mac) in enumerate(zip(*(entry[k] for k in fields))):
        here = location + '/' + str(i)
        legal = (len(trace) == 2 and all(type(j) is int and -1 <= j <= 3 for j in trace)
                 and not (trace[0] == -1 and trace[1] != -1))
        if not audit.check('trace_legal', legal, here, trace):
            continue
        if method != 'causal':
            expected = [(i + t) % 4 for t in range(2)] if method == 'equal' else list(fixed if method == 'fixed' else ())
            expected += [-1] * (2 - len(expected))
            audit.equal('static_trace', trace, expected, here)
        audit.equal('trace_macs', mac, trace_cost(trace, method), here)
        audit.check('hard_cap', INITIAL <= mac <= B and mac == int(mac), here, mac)
        audit.check('utility_range', math.isfinite(u) and 0 <= u <= 1 + TOL, here, u)
        audit.close('per_case_net', net, u - KAPPA * mac, here)
    for name, values in [('utility', entry['per_example_utility']), ('net', entry['per_example_net']),
                         ('dense_macs', entry['per_example_macs'])]:
        audit.close('aggregate', entry[name], statistics.mean(values), location + '/' + name)
    audit.equal('aggregate', entry['max_dense_macs'], max(entry['per_example_macs']), location + '/max')
    audit.check('losses', set(entry['losses']) == {'text', 'audio', 'image', 'video'}
                and all(math.isfinite(v) and v >= 0 for v in entry['losses'].values()), location)
    meter_check(audit, entry['execution'], expected_meter(sum(entry['per_example_macs']),
                 linear_calls(entry['trace'], method)), location + '/execution')


def preview_utility(prediction, target):
    ce = 0.
    for offset in range(0, 32, 8):
        logits = prediction[0][offset:offset + 8]
        chosen = max(range(8), key=lambda j: target[0][offset + j])
        top = max(logits)
        ce += top + math.log(sum(math.exp(v - top) for v in logits)) - logits[chosen]
    losses = [ce / (4 * math.log(8))]
    for m in range(1, 4):
        losses.append(statistics.mean((x - y) ** 2 for x, y in zip(prediction[m], target[m])) /
                      (1 if m == 1 else .25))
    q = [math.exp(-v) for v in losses]
    return .55 * statistics.mean(q) + .45 * math.prod(q)


def analyze(result, raw, source, manifest_path):
    audit = Audit()
    output = dict(schema='anchored-residual-independent-audit-v1', result_sha256=hashlib.sha256(raw).hexdigest(),
                  source_sha256=digest(source), selection=[], runs=[], groups=[], paired_arms=[],
                  hepta_minus_ordinary=[], manifest={}, limitations=[
        'Validation selection and gate are development evidence, not sealed test performance.',
        'Selection scores are retained means: checks argmax/ties, not another generator forward evaluation.',
        'Frozen tensor assertions originate in the runner; this reader verifies artifact bytes, not torch tensors.',
        'Batch-index hash matching verifies recorded paired identity; CUDA RNG batches are not regenerated here.',
        'Dense contractions exclude scalar/special functions, memory, and optimizer operations; timing is separate.',
        'Raw critic scores are not recorded by this runner; policy argmax cannot be independently replayed.',
        'Three serial first-validation-request repeats are not p95. No test dataset is constructed by this reader.'])
    output['metadata'] = {k: result.get(k) for k in ('protocol', 'complete', 'outcome', 'torch', 'device',
        'device_name', 'cuda_available', 'elapsed_seconds', 'test_evaluated')}
    bindings = dict(source_sha256=SOURCE_SHA, base_source_sha256=BASE_SHA,
                    base_result_sha256=BASE_RESULT_SHA, base_manifest_sha256=BASE_MANIFEST_SHA)
    audit.equal('source_binding', digest(source), SOURCE_SHA, 'source bytes')
    for name, value in bindings.items():
        audit.equal('source_binding', result.get(name), value, name)
    audit.equal('protocol', result.get('protocol'), 'anchored-residual-v1', 'protocol')
    audit.equal('complete', result.get('complete'), True, 'complete')
    audit.check('actual_device', result.get('cuda_available') is True and result.get('device') == 'cuda'
                and bool(result.get('device_name')), 'actual device receipt')
    for name, value in dict(kappa=KAPPA, budget=B, base_mac=INITIAL, action_macs=A, critic_mac=C).items():
        audit.equal('profile', result.get(name), value, name)
    audit.equal('work_bound', result['config']['max_seconds'], 540, 'work bound')
    audit.check('work_bound', 0 <= result['elapsed_seconds'] <= 540, 'actual work', result['elapsed_seconds'])
    rows = result['runs']; indexed = {(r['seed'], r['mode'], r['arm']): r for r in rows}
    expected_keys = set(itertools.product(SEEDS, MODES, ARMS))
    audit.check('coverage', len(rows) == 12 and set(indexed) == expected_keys, '12 unique runs')
    if len(indexed) != 12 or set(indexed) != expected_keys or not result['complete']:
        output.update(status='incomplete_or_invalid_coverage', checks=dict(audit.checked),
                      failures=dict(audit.failed), failure_details=audit.details)
        return output
    expected_refiner_gate = False
    for r in rows:
        key = (r['seed'], r['mode'], r['arm']); loc = '/'.join(map(str, key))
        audit.equal('parameters', [r[k] for k in ('frozen_registered_parameters', 'residual_parameters',
                    'controller_parameters')], [11512, 5280, 4186], loc)
        audit.equal('steps', r['residual_steps_executed'], 256, loc + '/adapter')
        expected_schedule = schedule(r['seed'])
        audit.equal('schedule', r['path_schedule'], [list(p) for p in expected_schedule], loc)
        audit.equal('training_log', [v['step'] for v in r['training_log']], list(range(16, 257, 16)), loc)
        audit.check('training_log', all(math.isfinite(v[k]) for v in r['training_log']
                    for k in ('loss', 'u0', 'u1', 'u2')), loc + '/finite')
        all_candidates, stop_scores = [], []
        audit.equal('selection', [s['step'] for s in r['selection']], [64, 128, 256], loc)
        for selection in r['selection']:
            candidates = selection['candidates']
            audit.equal('selection', [tuple(c['path']) for c in candidates], PATHS, loc + '/path order')
            audit.check('selection', all(math.isfinite(c['net']) for c in candidates), loc + '/scores')
            all_candidates.extend((selection['step'], c) for c in candidates)
            stop_scores.append(candidates[0]['net'])
            meter_check(audit, selection['execution'], expected_meter(256 * (INITIAL + 5 * sum(A)), 198), loc + '/selection')
        step, candidate = max(all_candidates, key=lambda v: v[1]['net'])
        audit.equal('selection', (r['selected_step'], r['fixed_path']), (step, candidate['path']), loc + '/winner')
        audit.equal('selection', r['select_net'], candidate['net'], loc + '/selected net')
        audit.equal('anchor', len(set(stop_scores)), 1, loc + '/frozen selection STOP')
        audit.equal('selection', r['select_stop_net'], stop_scores[0], loc + '/STOP net')
        audit.equal('selection', r['select_gain'], candidate['net'] - stop_scores[0], loc + '/gain')
        expected_refiner_gate |= bool(candidate['path']) and candidate['net'] > stop_scores[0]
        output['selection'].append(dict(seed=key[0], mode=key[1], arm=key[2], step=step,
                fixed_path=candidate['path'], net=candidate['net'], gain=candidate['net'] - stop_scores[0],
                selected_checkpoint_path_gains=[dict(path=c['path'], net_gain_over_stop=c['net'] - stop_scores[0])
                    for s in r['selection'] if s['step'] == step for c in s['candidates']]))
        phases = r['phases']
        meter_check(audit, phases['zero_residual_output_identity'], expected_meter(8 * (INITIAL + sum(A)), 54), loc + '/zero identity')
        for first, last in ((0, 64), (64, 128), (128, 256)):
            meter_check(audit, phases[f'residual_training_{first}_{last}'],
                        residual_training_meter(expected_schedule[first:last], r['arm']), loc + f'/training{first}:{last}')
    audit.equal('refiner_gate', result['refiner_gate']['passed'], expected_refiner_gate, 'global refiner gate')
    expected_controller_pass = False
    if expected_refiner_gate:
        for mode, arm in itertools.product(MODES, ARMS):
            rr = [indexed[s, mode, arm] for s in SEEDS]
            gaps = {m: [r['evaluation']['gate']['causal']['net'] - r['evaluation']['gate'][m]['net']
                        for r in rr] for m in ('none', 'fixed')}
            passed = all(statistics.mean(v) > 0 and sum(x > 0 for x in v) >= 2 for v in gaps.values())
            expected_controller_pass |= passed
            original = [g for g in result['controller_gate']['groups'] if (g['mode'], g['arm']) == (mode, arm)]
            audit.equal('controller_gate', len(original), 1, mode + '/' + arm)
            if original:
                audit.equal('controller_gate', original[0]['net_differences'], gaps, mode + '/' + arm + '/gaps')
                audit.equal('controller_gate', original[0]['seeds'], list(SEEDS), mode + '/' + arm + '/seeds')
                audit.equal('controller_gate', original[0]['passed'], passed, mode + '/' + arm + '/pass')
            output['groups'].append(dict(mode=mode, arm=arm, passed=passed,
                causal_minus_none=stat(gaps['none']), causal_minus_fixed=stat(gaps['fixed']),
                fixed_minus_none=stat([r['evaluation']['gate']['fixed']['net'] -
                                      r['evaluation']['gate']['none']['net'] for r in rr]),
                equal_minus_none=stat([r['evaluation']['gate']['equal']['net'] -
                                      r['evaluation']['gate']['none']['net'] for r in rr])))
        audit.equal('controller_gate', len(result['controller_gate']['groups']), 4, 'all groups')
        audit.equal('controller_gate', result['controller_gate']['passed'], expected_controller_pass, 'global controller gate')
    else:
        audit.check('controller_gate', 'controller_gate' not in result, 'no controller stage')
    expected_splits = {'gate', 'test', 'ood'} if expected_controller_pass else ({'gate'} if expected_refiner_gate else set())
    expected_outcome = ('completed_full_test_package' if expected_controller_pass else
                        'controller_gate_failed_test_not_opened' if expected_refiner_gate else
                        'refiner_gate_failed_no_controller_or_test')
    audit.equal('test_seal', result['test_evaluated'], expected_controller_pass, 'test flag')
    audit.equal('test_seal', result['outcome'], expected_outcome, 'outcome')
    for r in rows:
        loc = '/'.join(map(str, (r['seed'], r['mode'], r['arm'])))
        audit.equal('test_seal', set(r['evaluation']), expected_splits, loc + '/evaluation splits')
        audit.equal('steps', r['controller_steps_executed'], 240 if expected_refiner_gate else 0, loc + '/controller')
        phases = r['phases']; accounted = list(phases.values()) + [s['execution'] for s in r['selection']]
        phase_names = {'zero_residual_output_identity', 'residual_training_0_64',
                       'residual_training_64_128', 'residual_training_128_256'}
        if expected_refiner_gate:
            phase_names |= {stage + '_' + operation for stage in ('terminal', 'root')
                            for operation in ('tree', 'labels', 'training')}
        audit.equal('phase_coverage', set(phases), phase_names, loc)
        if expected_refiner_gate:
            for stage in ('terminal', 'root'):
                meter_check(audit, phases[stage + '_tree'], expected_meter(1024 * (INITIAL + 5 * sum(A)), 198), loc + '/' + stage + ' tree')
                meter_check(audit, phases[stage + '_labels'], expected_meter(4 * 1024 * C, 8) if stage == 'root'
                            else expected_meter(0, 0), loc + '/' + stage + ' labels')
                meter_check(audit, phases[stage + '_training'], expected_meter(120 * 128 * C, 240,
                    120 * 128 * (2 * 2040 + 3 * 40), 120 * 128 * C), loc + '/' + stage + ' fit')
        summary = dict(seed=r['seed'], mode=r['mode'], arm=r['arm'], selected_step=r['selected_step'],
                       fixed_path=r['fixed_path'], select_gain=r['select_gain'], evaluation={})
        for split, evaluations in r['evaluation'].items():
            audit.equal('evaluation_shape', set(evaluations), set(METHODS), loc + '/' + split)
            for method, entry in evaluations.items():
                evaluation_check(audit, entry, method, r['fixed_path'], loc + '/' + split + '/' + method)
                accounted.append(entry['execution'])
            summary['evaluation'][split] = {m: dict(utility=evaluations[m]['utility'], net=evaluations[m]['net'],
                dense_macs=evaluations[m]['dense_macs'], immediate_stop=sum(t[0] == -1 for t in evaluations[m]['trace']),
                cross_modal_two_action_paths=sum(t[0] >= 0 and t[1] >= 0 and t[0] != t[1] for t in evaluations[m]['trace']),
                per_request_net_positive_vs_stop=sum(x > y for x, y in zip(evaluations[m]['per_example_net'],
                                                                    evaluations['none']['per_example_net'])),
                trace_counts=dict(Counter(','.join(map(str, t)) for t in evaluations[m]['trace']))) for m in METHODS}
            summary['evaluation'][split]['contrasts'] = {left + '_minus_' + right: {
                metric: evaluations[left][metric] - evaluations[right][metric] for metric in ('utility', 'net', 'dense_macs')}
                for left, right in (('fixed', 'none'), ('equal', 'none'), ('causal', 'none'), ('causal', 'fixed'))}
        totals = {k: sum(p[k] for p in accounted) for k in METER_KEYS}
        remainder = {k: r['meter_final'][k] - totals[k] for k in METER_KEYS}
        if expected_refiner_gate:
            causal_possibilities = {(INITIAL + C, 20)} | {
                (INITIAL + 2 * C + sum(A[j] for j in p), 22 + 9 * len(p)) for p in PATHS if p}
            serial_possible = {(3 * (2 * INITIAL + sum(A[j] for j in r['fixed_path'])) + sum(v[0] for v in choices),
                                3 * (36 + 9 * len(r['fixed_path'])) + sum(v[1] for v in choices))
                               for choices in itertools.product(causal_possibilities, repeat=3)}
            audit.check('final_accounting', (remainder['forward_dense_macs'], remainder['linear_calls']) in serial_possible,
                        loc + '/serial remainder', remainder)
            audit.equal('timing', set(r['serial_latency_ms']), {'none', 'fixed', 'causal'}, loc + '/serial kinds')
            audit.check('timing', all(len(v) == 3 and all(math.isfinite(t) and t >= 0 for t in v)
                        for v in r['serial_latency_ms'].values()), loc + '/three repeats')
        else:
            audit.equal('final_accounting', remainder, {k: 0 for k in METER_KEYS}, loc + '/no unrecorded work')
        audit.equal('final_accounting', remainder['training_dense_macs'], 0, loc + '/no extra training')
        audit.equal('final_accounting', remainder['grad_enabled_forward_dense_macs'], 0, loc + '/no extra gradients')
        audit.equal('final_accounting', remainder['combined_dense_contractions'], remainder['forward_dense_macs'], loc + '/serial combined')
        meter_check(audit, r['meter_final'], expected_meter(r['meter_final']['forward_dense_macs'],
            r['meter_final']['linear_calls'], totals['training_dense_macs'], totals['grad_enabled_forward_dense_macs']), loc + '/final')
        summary.update(meter_final=r['meter_final'], serial_unitemized_accounting=remainder,
                       training={k: sum(p[k] for n, p in phases.items() if n.startswith('residual_training')) for k in METER_KEYS})
        output['runs'].append(summary)
    for seed, mode in itertools.product(SEEDS, MODES):
        left, right = (indexed[seed, mode, arm] for arm in ARMS)
        for name in ('initial_model_sha256', 'base_tensor_sha256', 'batch_index_sha256', 'path_schedule'):
            audit.equal('paired_identity', left[name], right[name], f'{seed}/{mode}/{name}')
        for split in expected_splits:
            for name in ('per_example_utility', 'per_example_net', 'per_example_macs', 'trace'):
                audit.equal('anchor', left['evaluation'][split]['none'][name], right['evaluation'][split]['none'][name], f'{seed}/{mode}/{split}/{name}')
        if expected_refiner_gate:
            for name in ('terminal_initial_sha256', 'root_initial_sha256'):
                audit.equal('paired_identity', left[name], right[name], f'{seed}/{mode}/{name}')
    for mode, split in itertools.product(MODES, sorted(expected_splits)):
        for method in METHODS:
            output['paired_arms'].append(dict(mode=mode, split=split, method=method, seeds=list(SEEDS),
                **{metric: stat([indexed[s, mode, 'latest']['evaluation'][split][method][metric] -
                                indexed[s, mode, 'initial_only']['evaluation'][split][method][metric] for s in SEEDS])
                   for metric in ('utility', 'net', 'dense_macs')}))
    for arm, split in itertools.product(ARMS, sorted(expected_splits)):
        for method in METHODS:
            output['hepta_minus_ordinary'].append(dict(arm=arm, split=split, method=method,
                net=stat([indexed[s, 'hepta', arm]['evaluation'][split][method]['net'] -
                          indexed[s, 'ordinary', arm]['evaluation'][split][method]['net'] for s in SEEDS])))
    output['totals'] = dict(successful_residual_optimizer_steps=sum(r['residual_steps_executed'] for r in rows),
        successful_controller_optimizer_steps=sum(r['controller_steps_executed'] for r in rows),
        evaluation_requests=sum(len(e['trace']) for r in rows for es in r['evaluation'].values() for e in es.values()),
        **{k: sum(r['meter_final'][k] for r in rows) for k in METER_KEYS})
    phase_seconds = sum(p['seconds'] for r in rows for p in r['phases'].values())
    selection_seconds = sum(s['execution']['seconds'] for r in rows for s in r['selection'])
    evaluation_seconds = sum(e['execution']['seconds'] for r in rows for es in r['evaluation'].values() for e in es.values())
    serial_seconds = sum(t / 1000 for r in rows for times in r.get('serial_latency_ms', {}).values() for t in times)
    timed_total = phase_seconds + selection_seconds + evaluation_seconds + serial_seconds
    audit.check('timing', timed_total <= result['elapsed_seconds'] + 1e-6, 'nonoverlapping measured phases')
    output['timing'] = dict(training_and_label_phase_seconds=phase_seconds, selection_seconds=selection_seconds,
        evaluation_seconds=evaluation_seconds, serial_seconds=serial_seconds,
        unitemized_overhead_seconds=result['elapsed_seconds'] - timed_total,
        note='First zero-output check includes CUDA initialization. Serial per-request costs are constrained by the final meter remainder; individual serial traces were not saved.')
    if manifest_path:
        manifest = json.loads(manifest_path.read_text()); root = manifest_path.parent
        files = manifest['files']; file_names = [f['path'] for f in files]
        names = {'result.json'} | {f'residual_{s}_{m}_{a}.pt' for s, m, a in expected_keys}
        if expected_refiner_gate:
            names |= {f'controllers_{s}_{m}_{a}.pt' for s, m, a in expected_keys}
            names |= {f'preview_gate_{s}_{m}_{a}.json' for s, m, a in expected_keys}
        audit.equal('manifest', set(file_names), names, 'exact inventory')
        audit.equal('manifest', len(file_names), len(names), 'no duplicates')
        audit.equal('manifest', manifest['request_id'], result['config']['request_id'], 'request id')
        for f in files:
            safe = Path(f['path']).name == f['path']
            audit.check('manifest', safe, 'safe member', f['path'])
            if safe:
                p = root / f['path']
                exists = audit.check('manifest', p.is_file(), f['path'] + '/exists')
                if exists:
                    audit.equal('manifest', p.stat().st_size, f['bytes'], f['path'] + '/bytes')
                    audit.equal('manifest', digest(p), f['sha256'], f['path'] + '/sha256')
        audit.equal('manifest', digest(root / 'result.json'), output['result_sha256'], 'analysis result membership')
        if expected_refiner_gate:
            for r in rows:
                preview = json.loads((root / r['preview_gate_file']).read_text())
                audit.equal('preview', [preview[k] for k in ('seed', 'mode', 'arm', 'split', 'example_index')],
                            [r['seed'], r['mode'], r['arm'], 'validation_gate810303', 0], r['preview_gate_file'])
                for kind in ('input', 'target', 'none_prediction', 'causal_prediction'):
                    audit.equal('preview', [len(v) for v in preview[kind]], [32, 32, 36, 108], kind)
                for method in ('none', 'causal'):
                    e = r['evaluation']['gate'][method]
                    audit.equal('preview', preview[method + '_trace'], e['trace'][0], method + '/trace')
                    audit.equal('preview', preview[method + '_dense_macs'], e['per_example_macs'][0], method + '/cost')
                    audit.close('preview_utility', preview_utility(preview[method + '_prediction'], preview['target']),
                                e['per_example_utility'][0], method + '/utility', 2e-6)
        output['manifest'] = dict(checked=True, sha256=digest(manifest_path), members=len(files))
    else:
        output['manifest'] = dict(checked=False, reason='No manifest argument; byte archive not audited.')
    output.update(status='pass' if not audit.failed else 'failed', checks=dict(audit.checked),
                  failures=dict(audit.failed), failure_details=audit.details)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--expected-result-sha')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() in {p.resolve() for p in (args.result, args.source, args.manifest) if p}:
        raise ValueError('Refuse overwriting inputs')
    raw = args.result.read_bytes()
    if args.expected_result_sha and hashlib.sha256(raw).hexdigest() != args.expected_result_sha:
        raise ValueError('Result bytes do not match declared SHA')
    report = analyze(json.loads(raw), raw, args.source, args.manifest)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False,
        default=lambda x: sorted(x) if isinstance(x, set) else str(x)) + '\n')
    print(json.dumps({k: report.get(k) for k in ('status', 'result_sha256', 'checks', 'failures', 'totals', 'manifest')}, indent=2))
    raise SystemExit(0 if report['status'] == 'pass' else 1)
