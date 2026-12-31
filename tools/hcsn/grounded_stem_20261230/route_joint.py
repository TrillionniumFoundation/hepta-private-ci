"""Reconstruct 48-column TRAIN inputs, recheck both 48-D certificates with no LP."""
import argparse
import json
from math import sqrt
from pathlib import Path

from route_belief import HERE, GRID, constraints, dual_bound, inputs, require, rms, sparse, witness


def posterior(xs):
    masses = [(1/24, 1/24) for _ in GRID]
    for x in xs:
        total = 0.
        for i, (p, h) in enumerate(GRID):
            a, b = masses[i]
            a, b = (1-h)*a+h*b, h*a+(1-h)*b
            a *= p if x == '+' else 1-p
            b *= p if x == '-' else 1-p
            total += a+b
            masses[i] = (a, b)
        masses = [(a/total, b/total) for a, b in masses]
    return [v for pair in masses for v in pair]


def pair_rms(col):
    ss = 0.
    for a, b in zip(col[::2], col[1::2]):
        ss += a*a+b*b
    return sqrt(max(ss/len(col), 1.e-12))


def read_joint(base, observations, field):
    require(len(base) == 24 and field['verdict'] == 'feasible', 'field')
    positive = sparse(field['positive_f32'], 48, f32=True)
    value = 0.
    for x, w in zip([*base, *posterior(observations)], positive):
        value += x*w
    return 2*value


def verify(root, report):
    rows, old, plans = inputs(root)
    require(report['protocol'] == '99a10f0015a2d9bf08f06a349f2050926156cae6'
            and report['schema'] == 'hepta.r3.joint.v1', 'frozen scope')
    require(len(rows) == report['rows'] == 384 and report['readout_dimension'] == 48
            and report['solver_dimension'] == 36 and report['lp_calls'] == 2, 'dimensions')
    obs = sum(len(r['observations']) for r in rows)
    require(report['observations'] == obs == 24576 and report['component_updates'] == 12*obs, 'counts')
    Q = [posterior(r['observations']) for r in rows]
    errors = []
    for i, q in enumerate(Q):
        require(all(v == Q[i ^ 1][j ^ 1] for j, v in enumerate(q)), 'joint mirror')
        total, estimate = 0., 0.
        for v in q:
            require(0 <= v <= 1, 'mass')
            total += v
        for a, b in zip(q[::2], q[1::2]):
            estimate += a-b
        errors.append((abs(total-1), abs(estimate-rows[i]['scores']['unknown_bayes'])))
    for key, values in zip(('posterior_total_error', 'observer_error'), zip(*errors)):
        require(max(values) == report[key] < 1.e-12, key)
    scales = [pair_rms(col) for col in zip(*Q)]
    require(scales == report['posterior_rms'] and scales[::2] == scales[1::2], 'exchange metric')
    # Additional sensitivity check on the same candidates, no re-solving.
    sequential = [rms(col) for col in zip(*Q)]
    outcome = {}
    for rep, prior in old.items():
        H = [[*r['features'][rep], *q] for r, q in zip(rows, Q)]
        require(all(h[j] == -H[i ^ 1][j] for i, h in enumerate(H) for j in range(24)), 'base mirror')
        con = constraints(rows, rep, prior, plans[rep])
        ids, signs, mu = con
        for i, row in enumerate(ids):
            require((row ^ 1) == ids[i ^ 1] and signs[i] == -signs[i ^ 1]
                    and mu[i] == mu[i ^ 1], 'constraint mirror')
        field = report['probes'][rep]
        dual = sparse(field['dual'], 354)
        pos = sparse(field['positive_f32'], 48, f32=True)
        require(dual[::2] == dual[1::2] and
                all(pos[j] == -pos[j+1] for j in range(24, 48, 2)), 'symmetric witness')
        def test(extra):
            args = H, con, prior+[0.]*24, plans[rep]['rms']+extra
            return {**dual_bound(*args, dual), **witness(*args, field, rows)}
        result = test(scales)
        require(all(field[k] == v for k, v in result.items()), 'certificate')
        require(not (result['in_budget'] and result['excludes4']), 'inconsistent')
        verdict = 'feasible' if result['in_budget'] else 'excluded' if result['excludes4'] else 'unresolved'
        require(verdict == field['verdict'], 'judgment')
        outcome[rep] = dict(verdict=verdict, record=result, sequential_same_witness=test(sequential))
    for mode in ('record', 'sequential_same_witness'):
        h, e = outcome['hcsn'][mode], outcome['ewma'][mode]
        require(h['in_budget'] and e['in_budget'] and h['cost_upper_e12'] < e['lower_e12'],
                'no strict edit-cost separation')
    return dict(train_only=True, exact_full_dimension=48, verified=outcome,
                sequential_unequal_pairs=sum(a != b for a, b in zip(sequential[::2], sequential[1::2])))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE.parent)
    cli.add_argument('--report', type=Path, default=HERE/'route_joint.json')
    args = cli.parse_args()
    print(json.dumps(verify(args.root, json.loads(args.report.read_bytes())), sort_keys=True))
