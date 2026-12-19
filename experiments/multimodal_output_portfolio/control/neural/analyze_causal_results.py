#!/usr/bin/env python3
"""Read-only analysis of the frozen causal experiment; no model fitting or tuning."""
import argparse
import hashlib
import json
import statistics
import struct
from collections import Counter
from pathlib import Path

METHODS = ('none', 'equal', 'fixed', 'old_feedback', 'privileged_two_stage', 'causal_two_stage')
SPLITS = ('test', 'ood')
MODES = ('hepta', 'ordinary')


def stat(values):
    return dict(values=values, mean=statistics.mean(values),
                sd=statistics.stdev(values) if len(values) > 1 else 0,
                minimum=min(values), maximum=max(values),
                positive=sum(x > 1e-10 for x in values),
                negative=sum(x < -1e-10 for x in values),
                zero=sum(abs(x) <= 1e-10 for x in values))


def analyze(result, raw):
    assert result['complete'] and len(result['runs']) == 6
    assert result['cuda_available'] is True and result['device'] == 'cuda'
    assert result['source_sha256'] == '3dd126ff60f7c09fc305081667a3afda51970f18ae490c99935729e4f64c05e7'
    assert result['base_source_sha256'] == '9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804'
    assert result['base_result_sha256'] == '4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138'
    check = Counter({k: 0 for k in ('requests', 'cap_violations', 'trace_cost_mismatches',
        'hook_cost_mismatches', 'net_value_mismatches', 'decision_rows',
        'score_bits_mismatches', 'decision_argmax_mismatches', 'receipt_budget_mismatches',
        'receipt_trace_mismatches', 'receipt_missing_or_duplicate')})
    out = dict(result_sha256=hashlib.sha256(raw).hexdigest(),
        meta={k: result.get(k) for k in ('protocol', 'source_sha256', 'base_source_sha256',
            'base_result_sha256', 'base_manifest_sha256', 'torch', 'cuda_available',
            'device', 'device_name', 'elapsed_seconds')},
        checks=check, aggregates={}, paired={}, hepta_minus_ordinary={}, training=[], selection=[])
    by_key = {(r['seed'], r['mode']): r for r in result['runs']}
    assert set(by_key) == {(s, m) for s in (11, 23, 37) for m in MODES}
    for run in result['runs']:
        B, initial, A, C = (run[k] for k in ('budget', 'base_mac', 'action_macs', 'critic_mac'))
        assert (B, initial, A, C) == (18336, 10368, [2352, 2352, 2448, 4176], 1632)
        assert (run['generator_parameters'], run['controller_parameters_each'],
                run['old_controller_parameters']) == (11512, 3322, 1661)
        assert run['training']['steps_per_policy'] == 240
        assert run['training']['actual_experimental_steps'] == 360
        training_row = {k: run[k] for k in ('seed', 'mode', 'training')}
        training_row['combined_dense_contractions_without_forward_double_count'] = {}
        for scope, steps in (('actual_shared_experiment', 360), ('causal_attributable', 240), ('privileged_attributable', 240)):
            t = run['training'][scope]
            training_row['combined_dense_contractions_without_forward_double_count'][scope] = (
                t['forward_dense_macs'] + t['training_dense_macs'] - steps * 128 * C)
        training_row['combined_scope'] = ('Training dense count already includes fitting forward; subtract '
            'the 128-example fitting forward once before combining with all forward hooks. '
            'Backward contractions remain analytic, not measured total hardware FLOPs.')
        out['training'].append(training_row)
        out['selection'].append({k: run[k] for k in ('seed', 'mode', 'validation')})
        for split in SPLITS:
            for method in METHODS:
                e = run['evaluation'][split][method]
                feedback = 'feedback' in method or 'stage' in method
                for i, (t, actual) in enumerate(zip(e['trace'], e['per_example_macs'])):
                    expected = initial
                    if feedback:
                        expected += C
                        if t[0] >= 0:
                            expected += A[t[0]]
                            if B - expected >= C:
                                expected += C + (A[t[1]] if t[1] >= 0 else 0)
                    else:
                        expected += sum(A[a] for a in t if a >= 0)
                    check['requests'] += 1
                    check['cap_violations'] += actual > B
                    check['trace_cost_mismatches'] += actual != expected
                    check['net_value_mismatches'] += abs(e['per_example_net'][i] -
                        (e['per_example_utility'][i] - .01 * actual / B)) > 1e-12
                check['hook_cost_mismatches'] += e['execution']['forward_dense_macs'] != sum(e['per_example_macs'])
                if method != 'causal_two_stage' or split != 'test':
                    continue
                seen = set()
                for row in e['decision_receipts']:
                    check['decision_rows'] += 1
                    key = row['example_index'], row['depth']
                    check['receipt_missing_or_duplicate'] += key in seen
                    seen.add(key)
                    i, depth = key
                    t = e['trace'][i]
                    before = B - initial if depth == 2 else B - initial - C - A[t[0]]
                    after = before - C
                    action = row['selected_action']
                    check['receipt_budget_mismatches'] += (row['remaining_before_critic'] != before or
                        row['remaining_after_critic'] != after or row['critic_mac'] != C or
                        row['reserved_emit'] != 0 or row['remaining_after_action'] !=
                        after - (A[action] if action >= 0 else 0))
                    check['receipt_trace_mismatches'] += action != t[2 - depth]
                    feasible = [0] + [j + 1 for j in range(4) if after >= A[j]]
                    chosen = max(feasible, key=lambda j: row['scores'][j]) - 1
                    check['decision_argmax_mismatches'] += chosen != action
                    check['score_bits_mismatches'] += sum(v != struct.unpack('<f', struct.pack('<I', bits & 0xffffffff))[0]
                        for v, bits in zip(row['scores'], row['raw_score_f32_bits']))
                for i, t in enumerate(e['trace']):
                    check['receipt_missing_or_duplicate'] += (i, 2) not in seen
                    second = t[0] >= 0 and B - initial - C - A[t[0]] >= C
                    check['receipt_missing_or_duplicate'] += second != ((i, 1) in seen)
    for mode in MODES:
        rr = [by_key[s, mode] for s in (11, 23, 37)]
        out['aggregates'][mode], out['paired'][mode] = {}, {}
        for split in SPLITS:
            out['aggregates'][mode][split], out['paired'][mode][split] = {}, {}
            for method in METHODS + ('offline_oracle',):
                ee = [r['evaluation'][split][method] for r in rr]
                out['aggregates'][mode][split][method] = dict(
                    utility=stat([e['utility'] for e in ee]), net=stat([e['net'] for e in ee]),
                    macs=stat([e.get('dense_macs', e.get('selected_path_macs')) for e in ee]),
                    immediate_stop=None if method == 'offline_oracle' else
                    [sum(t[0] == -1 for t in e['trace']) for e in ee])
            for left, right in (('causal_two_stage', 'privileged_two_stage'),
                ('causal_two_stage', 'fixed'), ('causal_two_stage', 'old_feedback'),
                ('privileged_two_stage', 'fixed'), ('equal', 'fixed')):
                pair = {k: stat([r['evaluation'][split][left][k] - r['evaluation'][split][right][k]
                    for r in rr]) for k in ('utility', 'net', 'dense_macs')}
                pair['per_seed_example_net_difference'] = [dict(seed=r['seed'], **stat([
                    a - b for a, b in zip(r['evaluation'][split][left]['per_example_net'],
                    r['evaluation'][split][right]['per_example_net'])])) for r in rr]
                out['paired'][mode][split][left + ' minus ' + right] = pair
    for split in SPLITS:
        out['hepta_minus_ordinary'][split] = {method: stat([
            by_key[s, 'hepta']['evaluation'][split][method]['net'] -
            by_key[s, 'ordinary']['evaluation'][split][method]['net'] for s in (11, 23, 37)])
            for method in METHODS}
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('result', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    raw = args.result.read_bytes()
    report = analyze(json.loads(raw), raw)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(checks=report['checks'], result_sha256=report['result_sha256']), indent=2))
