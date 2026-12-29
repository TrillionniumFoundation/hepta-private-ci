"""Prospective feasibility using only published forecasts. No outcome inputs."""
from fractions import Fraction
from hashlib import sha256
from itertools import chain
from math import comb, isfinite
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
FORWARD = HERE.parent / 'causal_forward_20261229'
PROSPECT = HERE.parent / 'causal_prospect_20261229'
PROBS = FORWARD / 'predictions' / 'forecasts.json'
SEAL = 'ec61fd5e204da70f31a3eed5930a8a7d6f7bdb0f4e6c15261183f69aa3d81efc'
TABLE = '1de9715663498ed766c988cb687770c6bdd2b98c14625ebfab9060bd4e1a4273'
PRIMARY = 'hcsn_modes'
REFERENCES = ['0.1B', 'jeffreys_transition']


def require(value, reason):
    if not value:
        raise ValueError(reason)


def data(path, expected):
    content = path.read_bytes()
    require(sha256(content).hexdigest() == expected, 'changed ' + path.name)
    return content


def panel():
    lock = data(FORWARD / 'LOCK.sha256', SEAL)
    for line in lock.decode().splitlines():
        digest, name = line.split()
        data(FORWARD / name, digest)
    original = json.loads(data(PROBS, TABLE))
    require(original['primary'] == PRIMARY and original['comparators'] == REFERENCES, 'comparisons')
    rows = original['rows']
    require(len({r['repo'] for r in rows}) == len(rows) == 26, 'cohort')
    keys = set(rows[0]['p_failure'])
    require(len(keys) == 27 and all(set(r['p_failure']) == keys for r in rows), 'predictors')
    for row in rows:
        require(all(isfinite(p) and 0 <= p <= 1 for p in row['p_failure'].values()), 'risk')
    return original


def delta(p, q, metric, y):
    # The published scorer evaluates these expressions in binary64.
    if metric == 'brier':
        return Fraction((p-y)**2 - (q-y)**2)
    require(metric == 'cost5', 'metric')
    return Fraction((int(6*p >= 1)-int(6*q >= 1)) * (1-6*y))


def bounds(pairs, min_observed, min_each):
    """Minimize mean, then separately minimize max leave-one-out mean.

    Each pair holds the per-source loss differences for labels 0 and 1.
    Every source also has a third choice, missing. Future transitions depend
    only on (count, positive count, minimum delta). The smallest sum for each
    such state dominates larger sums for BOTH objectives.
    """
    # All denominators of binary64 losses are powers of two.
    scale = max(x.denominator for x in chain.from_iterable(pairs))
    require(all(scale % x.denominator == 0 for x in chain.from_iterable(pairs)), 'non-dyadic')
    best = {(0, 0, None): 0}
    for j, row in enumerate(pairs):
        choices = [int(x * scale) for x in row]
        nxt = {}
        remaining = len(pairs) - j - 1
        for (n, k, a), total in best.items():
            if n + remaining >= min_observed:
                nxt[n, k, a] = min(total, nxt.get((n, k, a), total))
            for y, x in enumerate(choices):
                key = (n+1, k+y, x if a is None else min(x, a))
                nxt[key] = min(total+x, nxt.get(key, total+x))
        best = nxt
    possible = [(n, a, s) for (n, k, a), s in best.items()
                if n >= max(2, min_observed) and min(k, n-k) >= min_each]
    require(possible, 'no qualifying sample sizes')
    return (min(Fraction(s, scale*n) for n, _, s in possible),
            min(Fraction(s-a, scale*(n-1)) for n, a, s in possible))


def report():
    rows = panel()['rows']
    size = len(rows)
    minimum = (4*size+4)//5
    count = sum(comb(size, n)*sum(comb(n, k) for k in range(5, n-4))
                for n in range(minimum, size+1))
    results = dict(forecasts_sha256=TABLE, sources=size, min_observed=minimum, min_each=5,
                   label_and_missing_patterns=count, observations_used=0,
                   primary=PRIMARY, comparisons={}, actions=0)
    for reference in REFERENCES:
        risks = [(r['p_failure'][PRIMARY], r['p_failure'][reference]) for r in rows]
        differences = [r['repo'] for r, (p, q) in zip(rows, risks) if (6*p >= 1) != (6*q >= 1)]
        for metric in ('brier', 'cost5'):
            matrix = [[delta(p, q, metric, y) for y in (0, 1)] for p, q in risks]
            mean, worst = bounds(matrix, minimum, 5)
            out = dict(lowest_mean=float(mean), lowest_worst_leave_one_out=float(worst),
                       exact_lowest_mean=str(mean), exact_lowest_worst_leave_one_out=str(worst),
                       strict_robust_win_impossible=worst >= 0 or mean >= 0)
            if metric == 'cost5':
                out.update(discordant_actions=differences)
            results['comparisons'][reference+'_'+metric] = out
    results['observational_rule_impossible'] = any(
        x['strict_robust_win_impossible'] for x in results['comparisons'].values())
    return results


if __name__ == '__main__':
    print(json.dumps(report(), sort_keys=True, indent=2))
