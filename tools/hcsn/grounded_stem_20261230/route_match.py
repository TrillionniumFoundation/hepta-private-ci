"""Exact no-LP replay for the crossed-prior fields, using stored binary values."""
import argparse
import json
from pathlib import Path

from route_belief import (HERE, constraints, dual_bound, inputs, require, sparse, witness)
from route_joint import pair_rms, posterior


def winner(h, e):
    if 'failure' in h or 'failure' in e:
        return 'failed'
    if h['passed'] == 354 and h['cost_upper_e12'] < e['lower_e12']:
        return 'H'
    if e['passed'] == 354 and e['cost_upper_e12'] < h['lower_e12']:
        return 'E'
    return 'unseparated'


def verify_match(root, report):
    require(report['schema'] == 'hepta.r3.matched.v1' and
            report['protocol'] == 'd5f5b91bf5faab2705c4bfe74a06e51411be529f', 'protocol')
    rows, priors, plans = inputs(root)
    laws = {rep: constraints(rows, rep, w, plans[rep]) for rep, w in priors.items()}
    require(laws['hcsn'][:2] == laws['ewma'][:2], 'signs')
    envelope = list(map(max, laws['hcsn'][2], laws['ewma'][2]))
    maximum = list(map(max, plans['hcsn']['rms'], plans['ewma']['rms']))
    require(maximum == plans['ewma']['rms'], 'max price')
    Q = [posterior(r['observations']) for r in rows]
    require(all(q[j] == Q[i ^ 1][j ^ 1] for i, q in enumerate(Q) for j in range(24)), 'posterior')
    extra = list(map(pair_rms, zip(*Q)))
    require(extra[::2] == extra[1::2], 'paired price')
    H = {rep: [[*r['features'][rep], *q] for r, q in zip(rows, Q)] for rep in priors}
    expected = {'own/native'} | {p+'/'+s for p in ('own', 'max') for s in ('zero', 'H', 'E', 'Q')}
    require(set(report['probes']) == expected and report['lp_calls'] == 18 and
            report['observations'] == 24576 and report['component_updates'] == 294912, 'grid')
    results = {}
    passed = 0
    for key, pair in report['probes'].items():
        pricing, source = key.split('/')
        require(set(pair) == set(priors), 'both representations')
        for rep, f in pair.items():
            require('failure' not in f, (key, rep, 'failed candidate'))
            ids, signs, margins = laws[rep]
            if source != 'native':
                margins = envelope
            prior_name = {'native': rep, 'H': 'hcsn', 'E': 'ewma'}.get(source)
            old = priors[prior_name] if prior_name else [0.]*24
            w = old + ([1., -1.]*12 if source == 'Q' else [0.]*24)
            scale = (maximum if pricing == 'max' else plans[rep]['rms']) + extra
            args = H[rep], (ids, signs, margins), w, scale
            dual = sparse(f['dual'], 354)
            pos = sparse(f['positive_f32'], 48, f32=True)
            require(dual[::2] == dual[1::2] and all(pos[j] == -pos[j+1] for j in range(24, 48, 2)),
                    'mirror projection')
            proof = {**dual_bound(*args, dual), **witness(*args, f, rows)}
            require(all(f[k] == v for k, v in proof.items()), (key, rep, 'stored numbers'))
            passed += int(proof['in_budget'])
        results[key] = winner(pair['hcsn'], pair['ewma'])
    for p in ('own', 'max'):
        h, e = report['probes'][p+'/H'], report['probes'][p+'/E']
        results[p+'/H-E'] = winner(h['hcsn'], e['ewma'])
        results[p+'/E-H'] = winner(e['hcsn'], h['ewma'])
    require(results == report['comparisons'], 'strict comparison mismatch')
    return dict(checked_train_fields=18, accepted=passed, comparisons=results,
                differing_original_margins=sum(a != b for a, b in zip(laws['hcsn'][2], laws['ewma'][2])))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE.parent)
    cli.add_argument('--report', type=Path, default=HERE/'route_match.json')
    args = cli.parse_args()
    print(json.dumps(verify_match(args.root, json.loads(args.report.read_bytes())), sort_keys=True))
