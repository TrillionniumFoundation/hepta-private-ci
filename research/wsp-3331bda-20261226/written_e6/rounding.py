"""Separate a genuine tariff change from ordering effects on binary64 fees."""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from fractions import Fraction as F
from circuit import CODES,HERE,json,sha256
import audit as a


def initialize(w,ok):
    global WEIGHTS,ACCEPTED
    WEIGHTS,ACCEPTED = w,ok


def one(p):
    counts = Counter()
    worst = F(0)
    for path,_,_,_ in a.e.tree(p):
        replies = a.sch.events(path)
        prices = {}
        fees = {}
        for key in ('streaming','written','bp'):
            trace = a.sch.consume(a.compute(p,key,WEIGHTS,ACCEPTED),replies)
            actions,cost,_ = a.sch.physical(p,trace,replies)
            prices[key] = sum(CODES[p['read_price'][i]] for i,b in enumerate(actions) if b==2)
            fees[key] = cost
        counts['paths'] += 1
        assert prices['written']<=min(prices.values())
        for mode in ('bp','written'):
            delta = prices[mode]-prices['streaming']
            recorded = fees[mode]-fees['streaming']
            residual = abs(F(delta,200)-recorded)
            assert residual < F(1,10**13)
            worst = max(worst,residual)
            counts[mode+('_more' if delta>0 else '_less' if delta<0 else '_equal')] += 1
            if not delta and recorded:
                counts[mode+('_equal_tiny_up' if recorded>0 else '_equal_tiny_down')] += 1
        if fees['bp'] < fees['written']:
            assert prices['bp']==prices['written']
            counts['bp_lower_exact_float_fee_same_tariff'] += 1
    return counts,worst


def main():
    d = json.loads((HERE/'results.json').read_bytes())
    w,ok = a.freeze()
    assert d['selected_weights']==a.ev.digest(w)
    base = a.e.worlds.sample(a.SEED,2048,'written')
    panels = dict(iid=base,stress=list(map(a.ev.stress,base[:512])),
                  dense=[a.sch.dense(i,p) for i,p in enumerate(base[:512])])
    summary = {}
    with ProcessPoolExecutor(3,initializer=initialize,initargs=(w,ok)) as pool:
        for name,cases in panels.items():
            rows = list(pool.map(one,cases,chunksize=10))
            counts = Counter()
            for counter,_ in rows:
                counts.update(counter)
            ref = d['panels'][name]['counts']
            assert ref['paths']==counts['paths']
            assert ref['optimal_cheaper_paths']==counts['written_less']
            assert ref['bp_costlier_paths']==counts['bp_more']+counts['bp_equal_tiny_up']
            assert ref['bp_cheaper_paths']==counts['bp_less']+counts['bp_equal_tiny_down']
            summary[name] = dict(counts=dict(counts),max_absolute_rounding=float(max(x[1] for x in rows)))
    print(json.dumps(dict(plan_seal=d['seal'],panels=summary,
                          source=sha256((HERE/'rounding.py').read_bytes()).hexdigest()),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
