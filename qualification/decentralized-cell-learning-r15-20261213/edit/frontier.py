"""Lower envelope of median wall clocks as bandwidth changes. Counterfactual links."""
import json
from fractions import Fraction as F
from pathlib import Path
from itertools import combinations
from statistics import median

D = Path(__file__).resolve().parent
NO_MASK = ('full', 'raw64', 'private16', 'progress16', 'delta16')


def frontier(cost, rtt, policy_set, seed13):
    # Independent variable is 1/(nominal Mbit per second).
    terms = {}
    for m in ('r13','anchor'):
        for p, datum in cost[m].items():
            if policy_set == 'no_mask' and p not in NO_MASK:
                continue
            measurements = datum['trials'][:1] if seed13 else datum['trials']
            terms[m+'/'+p] = [(F(round(z['total_s']*1e9), 10**9) + z['rtts']*F(rtt,1000),
                               8*F(z['bytes'],10**6)) for z in measurements]
    cuts = {F(0)}
    for (a,b),(c,d) in combinations(sum(terms.values(), []), 2):
        if d != b and (a-c)/(d-b) > 0:
            cuts.add((a-c)/(d-b))
    cuts = sorted(cuts)
    result = []
    for lo,hi in zip(cuts, cuts[1:]+[None]):
        x = (lo+hi)/2 if hi else lo+1
        key = min(terms, key=lambda k: median(a+b*x for a,b in terms[k]))
        if result and result[-1][1] == key:
            continue
        result.append([float(1/lo) if lo else None, key])
    return result


def compute():
    cost = json.loads((D/'result.json').read_text())['cost']
    return {f'{kind}_{rtt}ms_{run}': frontier(cost,rtt,kind,run=='seed13')
            for kind in ('no_mask','all') for rtt in (1,20) for run in ('seed13','median')}


if __name__ == '__main__':
    data = compute()
    (D/'frontier.json').write_text(json.dumps(data, indent=1)+'\n')
    for k,v in data.items():
        print(k, v)
