"""One posthoc distribution analysis; no generator, scorer, native code or targets."""
import argparse
import datetime
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time
import traceback

import numpy as np

from gap_common import (COMPARATORS, MANIFESTS, POLICIES, RECEIPTS, SEEDS, SPANS,
    TOLERANCE, arrays, closed, dump, identity, members, require, save_arrays,
    score_values, source_gate)

def counterexample():
    reward = (F(1), F(9, 10), F(0))
    laws = ((F(2, 5), F(7, 20), F(1, 4)), (F(39, 100), F(2, 5), F(21, 100)))
    rows = []
    for law in laws:
        action = max(range(3), key=lambda k: law[k])
        require(sum(law) == 1 and law.count(law[action]) == 1, 'Invalid exact counterexample')
        point = tuple(F(int(k == action)) for k in range(3))
        tv = sum(abs(a-b) for a, b in zip(law, point)) / 2
        value = sum(p*r for p, r in zip(law, reward))
        require(tv == 1-law[action] and abs(value-reward[action]) <= tv, 'Exact bound failed')
        rows.append(dict(stochastic=value, greedy=reward[action], tv=tv, action=action))
    require(rows[1]['stochastic']-rows[0]['stochastic'] == F(7, 200)
            and rows[1]['greedy']-rows[0]['greedy'] == -F(1, 10), 'Counterexample delta differs')
    return [{name: str(value) if isinstance(value, F) else value for name, value in row.items()} for row in rows]

def distribution(folder, ids, record):
    collected = {name: [] for name in ('tv', 'leak', 'mass_residual', 'support_excess')}
    for start in range(0, 359, 64):
        batch = arrays(folder / f'law_{start:04d}.npz')
        rows = min(64, 359-start)
        require(np.array_equal(batch['id'], ids[start:start+rows]), 'Law input order differs')
        p, q = (batch['mass_' + mode] for mode in ('stochastic', 'greedy'))
        require(all(v.dtype == np.float64 and v.shape == (rows, 320) and np.isfinite(v).all()
                    and (v >= 0).all() for v in (p, q)), 'Invalid mass arrays')
        ps, qs = p.sum(-1), q.sum(-1)
        residual = np.maximum(np.abs(ps-1), np.abs(qs-1))
        require((residual <= 2e-13).all(), 'Original probability normalization differs')
        p, q = p/ps[:, None], q/qs[:, None]
        support = q > 0
        excess = np.where(support, p-q, 0).max(-1)
        tv = np.abs(p-q).sum(-1)/2
        leak = 1-np.where(support, p, 0).sum(-1)
        require((excess <= TOLERANCE).all() and (np.abs(tv-leak) <= TOLERANCE).all()
                and (tv >= 0).all() and (tv <= 1+TOLERANCE).all(), 'Complete-history support formula failed')
        for key, value in dict(tv=tv, leak=leak, mass_residual=residual, support_excess=excess).items():
            collected[key].append(value)
        record['law_batches'] += 1
    return {key: np.concatenate(value) for key, value in collected.items()}

def descriptives(value):
    return dict(mean=float(value.mean()), minimum=float(value.min()), maximum=float(value.max()),
        positive=int(np.count_nonzero(value > 0)), negative=int(np.count_nonzero(value < 0)),
        zero=int(np.count_nonzero(value == 0)), n=len(value))

def compare(output, seed, comparator, left, right, left_tv, right_tv, ids):
    delta_s = left['stochastic']['utility']-right['stochastic']['utility']
    delta_g = left['greedy']['utility']-right['greedy']['utility']
    radius = SPANS['utility'] * (left_tv+right_tv)
    lower, upper = delta_s-radius, delta_s+radius
    require((delta_g >= lower-2*TOLERANCE*SPANS['utility']).all()
            and (delta_g <= upper+2*TOLERANCE*SPANS['utility']).all(), 'Cross-version gap escaped interval')
    values = dict(delta_stochastic=delta_s, delta_greedy=delta_g, radius=radius, lower=lower, upper=upper)
    save_arrays(output / f'pair_{seed}_joint_minus_{comparator}.npz', dict(id=ids, **values))
    return dict(seed=seed, comparator=comparator, **{key: descriptives(v) for key, v in values.items()}), values

def main():
    parser = argparse.ArgumentParser(__doc__)
    for name in ('export', 'score', 'execution', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--publication', required=True)
    args = parser.parse_args()
    require(all(not args.output.resolve().is_relative_to(getattr(args, name).resolve())
                for name in ('export', 'score', 'execution')), 'Analysis must not alter inputs')
    args.output.mkdir(parents=True, exist_ok=False)
    started, code, inputs = time.monotonic(), 1, None
    record = dict(schema='hepta.stochastic-greedy-gap.analysis.v1', posthoc=True,
        source_publication=args.publication, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        completed=[], law_batches=0, bounded_metric_pairs=0, model_executed=False,
        targets_file_opened=False, new_training=False, original_modes_selected=False,
        validation_previously_used=True, automatic_retry=False, python=sys.version,
        numpy=np.__version__, tolerance=TOLERANCE, spans=SPANS)
    try:
        record['source_before'] = source_gate(args.freeze_sha256)
        require(sys.version_info[:3] == (3, 12, 16) and np.__version__ == '2.3.5', 'Different analysis runtime')
        require(len(args.publication) == 40 and all(c in '0123456789abcdef' for c in args.publication), 'Invalid publication')
        inputs = {key: closed(getattr(args, key), digest) for key, digest in MANIFESTS.items()}
        record['input_member_counts'] = {key: len(value) for key, value in inputs.items()}
        for stage, tool_name in (('export', 'TOOL_WAIT_02.json'), ('score', 'TOOL_WAIT_01.json')):
            path = args.execution / stage / 'EXIT_RECEIPT.json'
            require(identity(path)['sha256'] == RECEIPTS[stage], 'Actual exit receipt changed')
            receipt = json.loads(path.read_bytes())
            parent = json.loads((args.execution / stage / 'ACTUAL_WAIT.json').read_bytes())
            tool = json.loads((args.execution / stage / tool_name).read_bytes())
            require(receipt['actual_exit_code'] == parent['actual_exit_code'] == tool['exit_code'] == 0
                    and receipt['source_publication'] == '897d7ff62f206a54ffb616fa532b34701c9eb75c'
                    and all(receipt[k] is True for k in ('exit_confirmed', 'output_complete', 'output_durable')),
                    'Actual evaluation exit is not established')
        record['exact_counterexample'] = counterexample()
        ids = arrays(args.export / 'input_ids.npz')['id']
        require(ids.dtype == np.int64 and ids.shape == (359,) and len(np.unique(ids)) == 359, 'Wrong inputs')
        dump(args.output / 'START.json', record)
        laws, scores, rows = {}, {}, []
        for seed in SEEDS:
            for policy in POLICIES:
                record['active'] = dict(seed=seed, policy=policy)
                law = distribution(args.export / f'{seed}_{policy}', ids, record)
                values = {mode: score_values(args.score, seed, policy, mode, ids) for mode in ('stochastic', 'greedy')}
                detail, saved = {}, dict(id=ids, **law)
                for metric, span in SPANS.items():
                    delta = values['stochastic'][metric]-values['greedy'][metric]
                    bound = span*law['tv']
                    residual = np.abs(delta)-bound
                    require((residual <= TOLERANCE*max(1, span)).all(), 'Metric gap exceeds total-variation bound: '+metric)
                    saved.update({metric+'_delta':delta, metric+'_bound':bound, metric+'_residual':residual})
                    detail[metric] = dict(delta=descriptives(delta), bound=descriptives(bound),
                        maximum_numeric_excess=float(residual.max()))
                    record['bounded_metric_pairs'] += len(ids)
                save_arrays(args.output / f'law_{seed}_{policy}.npz', saved)
                rows.append(dict(seed=seed, policy=policy, tv=descriptives(law['tv']), metrics=detail,
                    max_mass_residual=float(law['mass_residual'].max()),
                    max_support_excess=float(law['support_excess'].max()),
                    max_tv_leak_difference=float(np.abs(law['tv']-law['leak']).max())))
                laws[(seed, policy)], scores[(seed, policy)] = law, values
                record['completed'].append(f'{seed}_{policy}')
            fixed = score_values(args.score, seed, 'static_T', 'fixed', ids)
            scores[(seed, 'static_T')] = dict(stochastic=fixed, greedy=fixed)
            laws[(seed, 'static_T')] = dict(tv=np.zeros(359))
        require(record['law_batches'] == 72 and record['bounded_metric_pairs'] == 21540
                and len(record['completed']) == 12, 'Incomplete predeclared scope')
        paired = []
        for seed in SEEDS:
            for comparator in COMPARATORS:
                row, _ = compare(args.output, seed, comparator, scores[(seed, 'joint')],
                    scores[(seed, comparator)], laws[(seed, 'joint')]['tv'], laws[(seed, comparator)]['tv'], ids)
                paired.append(row)
        for comparator in COMPARATORS:
            pooled = {policy: {mode: {'utility': np.stack([
                scores[(seed, policy)][mode]['utility'] for seed in SEEDS]).mean(0)}
                for mode in ('stochastic', 'greedy')} for policy in ('joint', comparator)}
            pooled_tv = {policy: np.stack([laws[(seed, policy)]['tv'] for seed in SEEDS]).mean(0)
                         for policy in ('joint', comparator)}
            row, _ = compare(args.output, 'pooled', comparator, pooled['joint'], pooled[comparator],
                             pooled_tv['joint'], pooled_tv[comparator], ids)
            paired.append(row)
        dump(args.output / 'policy_bounds.json', rows)
        dump(args.output / 'comparison_bounds.json', paired)
        record.update(distinct_input_ids=359, seeds_averaged_before_pooled_pairing=True,
            policy_rows=len(rows), comparison_rows=len(paired), inference_latency_claimed=False)
        code = 0
    except BaseException:
        record['failure'] = traceback.format_exc()
        print(record['failure'], file=sys.stderr, flush=True)
    try:
        record['source_after'] = source_gate(args.freeze_sha256)
        require(record['source_before'] == record['source_after'], 'Source changed during analysis')
        if inputs is not None:
            require(inputs == {key: closed(getattr(args, key), digest) for key, digest in MANIFESTS.items()}, 'Inputs changed')
            record['inputs_unchanged'] = True
    except BaseException:
        code = 1
        record['identity_failure'] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic()-started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / 'RESULT.json', record)
    dump(args.output / 'MANIFEST.json', members(args.output))
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed=len(record['completed']))), flush=True)
    return code

if __name__ == '__main__':
    raise SystemExit(main())
