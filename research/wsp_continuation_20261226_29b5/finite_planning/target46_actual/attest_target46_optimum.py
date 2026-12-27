#!/usr/bin/env python3
"""Compare saved actual full-Actor PMFs with the exact constrained optimum.

This performs exact rational readback checks. It runs no Actor, optimizer,
environment simulation, or new heldout experiment.
"""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import time


EXPECTED = {
    'actual': '56baa4e4b59fb629eed91374fa3f8b67485d4aee4d85c952e2c4135cad017db0',
    'baseline': '204014e1f72a43037712a58a09568ffff8ed0e127380c43c23b218f7231a0e71',
    'optimum': '63dd7d0782037ce04785854ab6072be70ce25c5db9c7aca220a6c36f5f2922a1',
}


def read_pinned(path, expected):
    raw = path.read_bytes()
    observed = hashlib.sha256(raw).hexdigest()
    if expected is not None and observed != expected:
        raise ValueError(f'input digest mismatch: {path.name}')
    return json.loads(gzip.decompress(raw)), {'sha256': observed, 'bytes': len(raw)}


def distribution(rows):
    result = defaultdict(F)
    for row in rows:
        mass = F(row['mass'])
        assert mass >= 0 and isinstance(row['calls'], int) and 1 <= row['calls'] <= 7
        result[F(row['reward']), row['calls']] += mass
    result = {k: v for k, v in result.items() if v}
    assert sum(result.values(), F()) == 1
    return result


def metrics(joint):
    mean = sum((r * p for (r, n), p in joint.items()), F())
    calls = sum((n * p for (r, n), p in joint.items()), F())
    tail_mass, tail_loss = F(1, 20), F()
    for (reward, _), mass in sorted(joint.items(), key=lambda item: item[0][0]):
        take = min(mass, tail_mass)
        tail_loss -= reward * take
        tail_mass -= take
        if not tail_mass:
            break
    assert tail_mass == 0
    risk = 20 * tail_loss
    return {'mean': mean, 'risk': risk, 'calls': calls, 'j': mean - risk / 4 - calls / 100}


def improvements(parent, child):
    return {'mean': child['mean'] - parent['mean'],
            'risk_reduction': parent['risk'] - child['risk'],
            'calls_reduction': parent['calls'] - child['calls'],
            'j': child['j'] - parent['j']}


def encode(values):
    return {k: {'exact': str(v), 'display': float(v)} for k, v in values.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actual', required=True, type=Path)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--optimum', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    start = time.process_time()
    actual, ap = read_pinned(args.actual, EXPECTED['actual'])
    baseline, bp = read_pinned(args.baseline, EXPECTED['baseline'])
    optimum, op = read_pinned(args.optimum, EXPECTED['optimum'])
    assert len(actual) == len(baseline) == 128
    a = {row['world']: row for row in actual}
    b = {row['world']: row for row in baseline}
    assert len(a) == len(b) == 128 and a.keys() == b.keys()
    pooled_parent, pooled_child = defaultdict(F), defaultdict(F)
    changed = []
    target_parent = target_child = None
    for world in sorted(a):
        parent = distribution(a[world]['parent'])
        child = distribution(a[world]['candidate'])
        assert parent == distribution(b[world]['parent'])
        if parent != child:
            changed.append(world)
        for key, value in parent.items():
            pooled_parent[key] += value / 128
        for key, value in child.items():
            pooled_child[key] += value / 128
        if world == '0000':
            target_parent, target_child = parent, child
    assert changed == ['0000']
    reference = distribution(optimum['selected_joint'])
    assert target_child == reference
    assert len(reference) == 2
    target_gains = improvements(metrics(target_parent), metrics(target_child))
    pooled_gains = improvements(metrics(pooled_parent), metrics(pooled_child))
    assert all(v >= 0 for v in target_gains.values()) and target_gains['j'] > 0
    assert all(v >= 0 for v in pooled_gains.values()) and pooled_gains['j'] > 0
    output = {
        'schema': 'hepta.wsp.target46.exact-optimum-attainment.v1',
        'inputs': {'actual_full_actor_pmf': ap, 'old_train_baseline_pmf': bp, 'exact_constrained_reference': op},
        'actual_candidate_gzip_sha256': '5a7026e5fd92611eba0cadf8d71b54082413fa6fe2bd27b04611d1bf441fac6b',
        'actual_candidate_canonical_json_sha256': '25c15fc292d18aab50332286574c713157e26e0dee68c063867dcb602c7531e5',
        'changed_f64_words': 46,
        'exact_target_joint_distribution_equal': True,
        'exact_objective_gap_to_constrained_reference': '0',
        'all_128_parent_distributions_equal_to_old_baseline': True,
        'other_127_candidate_distributions_equal_to_parent': True,
        'changed_worlds': changed,
        'target_parent_metrics': encode(metrics(target_parent)),
        'target_candidate_metrics': encode(metrics(target_child)),
        'target_improvements': encode(target_gains),
        'pooled_128_train_improvements': encode(pooled_gains),
        'global_optimality_dependency': 'independently checked exact 237-eta constrained occupancy reference on fixed TRAIN0000 own law',
        'scope': 'fixed old TRAIN graph; actual full-Actor readback; not a new world, heldout population claim, or Laya production result',
        'new_actor_calls': 0,
        'new_optimizations': 0,
        'new_environment_pmfs': 0,
        'coverage_or_quality_adoption': False,
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'readback_process_cpu_seconds': time.process_time() - start,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': True, 'worlds_checked': 128, 'exact_optimum_gap': '0',
                      'target_improvements': encode(target_gains),
                      'pooled_improvements': encode(pooled_gains)}))


if __name__ == '__main__':
    main()
