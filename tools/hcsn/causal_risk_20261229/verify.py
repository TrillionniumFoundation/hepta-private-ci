"""Independent stream-by-stream verification. No model launch or HIA compiler."""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import math
import numpy as np


HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'causal_stem_20261229'


def require(test, reason):
    if not test:
        raise ValueError(reason)


def stream(y, modes, table):
    # Exact integer recurrence for the active output coordinate. Boundary is
    # not read out in this specialization. The prior, posterior and evidence
    # masses index four mode identities.
    q = 1 << 24
    def encode(p):
        return math.floor((3/8+p/16)*q+.5)
    def decode(a):
        return min(1., max(0., 16*(a/q-3/8)))
    p = [encode(m[3]) for m in modes]
    weights = [m[0] for m in modes]
    smooth = 0.
    counts = [[0,0],[0,0]]
    failures = 0
    for i, actual in enumerate(y[:-1]):
        if i:
            counts[y[i-1]][actual] += 1
        failures += actual
        smooth = .75*smooth + (1-2*actual)/4
        risk = []
        for j, (_,lo,hi,pi) in enumerate(modes):
            current = decode(p[j])
            likelihood = (lo,hi) if actual else (1-lo,1-hi)
            evidence = (1-current)*likelihood[0]+current*likelihood[1]
            posterior = current*likelihood[1]/evidence
            require(table[3][j]==3*q//4 and table[4][j]==round((3/8+pi/16)*q/4),
                    'unexpected coefficient table')
            p[j] = (3*encode(posterior)+2)//4 + table[4][j]
            weights[j] *= evidence
            risk.append(lo + (hi-lo)*decode(p[j]))
        total = math.fsum(weights)
        weights = [v/total for v in weights]
        if i>=7:
            yield dict(ewma=.5-.45*smooth, prior=.1, shrunk_ewma=.4-.3375*smooth,
                       persist=actual, laplace=(1+failures)/(3+i),
                       jeffreys_transition=(.5+counts[actual][1])/(1+sum(counts[actual])),
                       burst=math.fsum(w*r for w,r in zip(weights,risk)), single=risk[1])


def audit(root):
    result = json.loads((root/'evaluation.json').read_bytes())
    for name, digest in result['artifacts'].items():
        p = (root if name.endswith('.npz') else HERE)/name
        require(sha256(p.read_bytes()).hexdigest()==digest, 'file mismatch')
    previous = {e[1] for f in ('panel','reserve')
                for row in json.loads((PRIOR/(f+'.json')).read_bytes()) for e in row['events']}
    batches = json.loads((HERE/'public_panel.json').read_bytes())
    kept = [r for r in batches if not any(k in previous for k in r['run_ids'])]
    with np.load(root/'forecasts.npz',allow_pickle=False) as z:
        table = {key:z[key].tolist() for key in z.files}
    expected = [i for row in kept for i in row['run_ids'][8:]]
    require(table['run_id']==expected and len(set(expected))==len(expected), 'identity')
    require(table['failure']==[1-v for row in kept for v in row['y'][8:]], 'alignment')
    predictions = list(v for row in kept for v in stream([1-a for a in row['y']],
                 result['filter']['modes'], result['filter']['q24']))
    require(len(predictions)==len(expected), 'forecast count')
    per_method = {name:max(abs(value[name]-table[name][i]) for i,value in enumerate(predictions))
                  for name in predictions[0]}
    require(max(per_method.values())<1e-10, 'raw score')
    table['always_alarm'] = [1.]*len(expected)
    table['never_alarm'] = [0.]*len(expected)
    errors = []
    for name, report in result['full']['methods'].items():
        start = 0
        grouped = defaultdict(list)
        counts = {w:[0,0] for w in (1,5,20)}
        for row in kept:
            n = len(row['run_ids'])-8
            cost = []
            for i in range(start,start+n):
                p = min(1.,max(0.,table[name][i]))
                y = table['failure'][i]
                units = [(y-p)**2]
                for w in counts:
                    alarm = p>=1/(1+w)
                    fp, fn = int(alarm and not y), int(not alarm and y)
                    counts[w][0] += fp
                    counts[w][1] += fn
                    units.append(fp+w*fn)
                cost.append(units)
            grouped[row['repo']].append([math.fsum(col)/n for col in zip(*cost)])
            start += n
        byrepo = [[math.fsum(col)/len(g) for col in zip(*g)] for g in grouped.values()]
        pooled = [math.fsum(col)/len(byrepo) for col in zip(*byrepo)]
        errors.append(abs(pooled[0]-report['brier']))
        for j,(w,(fp,fn)) in enumerate(counts.items(),1):
            r = report['costs'][str(w)]
            require((fp,fn)==(r['fp'],r['fn']), 'event counts')
            errors.append(abs(pooled[j]-r['macro']))
    require(max(errors)<1e-12, 'score mismatch')
    return {'scored':len(expected), 'methods':len(result['full']['methods']),
            'independent_forecast_max_abs':per_method, 'macro_loss_max_abs':max(errors),
            'decision_count_checks':len(result['full']['methods'])*3*2,
            'scope':'scalar controls from original outcomes, dense forecasts read from recorded output'}


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    print(json.dumps(audit(ap.parse_args().folder), indent=2,allow_nan=False))
