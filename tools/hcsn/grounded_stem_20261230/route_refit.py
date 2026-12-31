"""Check all restricted certificates and the shared selection without an LP."""
import argparse
import json
from pathlib import Path

from route_belief import (HERE, constraints, digest, dual_bound, inputs, require,
                          sparse, witness)
from route_joint import pair_rms, posterior

IDS = (0, 2, 7)
REPS = ('hcsn', 'ewma')


def active(mask):
    return [v for i, v in enumerate(IDS) if mask & (1 << i)]


def verify(root, report):
    require(report['schema'] == 'hepta.hcsn.restricted.v1' and
            report['protocol'] == '481e3cf3d0e9cfac5eb7e93e5eda8b3b2b5eabaf' and
            tuple(report['order']) == IDS and report['lp_calls'] == 12, 'freeze')
    raw = (HERE/'route_belief.json').read_bytes()
    empty = json.loads(digest(raw, 'e4bda66bf0508b812d2d6d76c353260956c95c5f8277b590a7b3ae6abbfa605a'))
    raw = (HERE/'route_joint.json').read_bytes()
    full = json.loads(digest(raw, 'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf'))
    rows, old, probes = inputs(root)
    require(len(rows) == report['rows'] == 384, 'train')
    Q = [posterior(r['observations']) for r in rows]
    extra = [pair_rms(col) for col in zip(*Q)]
    require(extra == full['posterior_rms'], 'scales')
    for rep in REPS:
        variants = report['probes'][rep]
        require([v['mask'] for v in variants] == list(range(8)), 'order')
        con = constraints(rows, rep, old[rep], probes[rep])
        X = [row['features'][rep]+q for row, q in zip(rows, Q)]
        for mask, v in enumerate(variants):
            if mask == 0:
                source, cols = empty['probes'][rep]['original'], list(range(24))
            elif mask == 7:
                source, cols = full['probes'][rep], list(range(48))
                require(v == dict(mask=7, models=list(IDS), **source), 'existing full')
            else:
                source, cols = v, list(range(24))
                for j in active(mask):
                    cols += [24+2*j, 25+2*j]
                require(v['models'] == active(mask) and v['idx'] == cols, 'allowed')
            scale = [probes[rep]['rms'][i] if i < 24 else extra[i-24] for i in cols]
            prior = old[rep]+[0.]*(len(cols)-24)
            H = [[x[i] for i in cols] for x in X]
            pairs = [(cols.index(i), w) for i, w in source['positive_f32']]
            pos = sparse(pairs, len(cols), f32=True)
            require(all(pos[j] == -pos[j+1] for j in range(24, len(pos), 2)), 'paired weights')
            dual = sparse(source['dual'], 354)
            args = H, con, prior, scale
            proof = dual_bound(*args, dual)
            proof.update(witness(*args, dict(positive_f32=pairs), rows))
            require(all(source[k] == value for k, value in proof.items()), 'certificate')
            require(all(v[k] == proof[k] for k in ('lower_e12', 'excludes4', 'in_budget')), 'gate')
            require(not (proof['in_budget'] and proof['excludes4']), 'dual')
            verdict = 'feasible' if proof['in_budget'] else 'excluded' if proof['excludes4'] else 'unresolved'
            require(v['verdict'] == verdict, 'status')
    variants = report['probes']
    feasible = []
    for i in range(8):
        rows_ = [variants[r][i] for r in REPS]
        if all(v['in_budget'] for v in rows_):
            feasible.append(dict(size=len(active(i)), mask=i,
                                 worst=max(v['cost_upper_e12'] for v in rows_)))
    feasible.sort(key=lambda v: (v['size'], v['worst'], v['mask']))
    require(feasible == report['shared'] and report['selected'] == feasible[0]['mask'], 'choice')
    lower = all(any(variants[r][i]['excludes4'] for r in REPS)
                for i in range(8) if len(active(i)) < feasible[0]['size'])
    require(lower == report['shared_minimum'], 'minimality')
    return dict(ok=True, lp_calls_in_verifier=0, certificates=16, selected=active(report['selected']),
                shared_minimum=lower)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--check', type=Path, default=HERE/'route_refit.json')
    args = parser.parse_args()
    print(json.dumps(verify(args.root, json.loads(args.check.read_text(encoding='utf-8-sig')))))
