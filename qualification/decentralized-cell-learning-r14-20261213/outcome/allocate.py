"""Explore paired verification on the 26 disagreements. Every planner except oracle is label-blind."""
from collections import defaultdict
from fractions import Fraction as F
import json
import numpy as np
from replay import D, sha, row, value, best, combine
from single_arm import UNIT


def paths(noise, center):
    weights = [abs(int(n)) for n in noise]
    a = np.ones(1,dtype=np.int64)
    for w in weights:
        c = np.zeros(len(a)+2*w,dtype='i8')
        c[:len(a)] += a
        c[2*w:] += a
        a = c
    assert a.sum() == (1<<len(noise))
    cut = sum(weights)-center
    return dict(nonpositive=int(a[:max(0,cut+1)].sum())/(1<<len(noise)),
                sd=float(np.linalg.norm(weights))/(UNIT*71),
                all_positive=bool(cut<0))


def run():
    by=defaultdict(list)
    for t in json.loads((D/'panel.json').read_text())['tasks'].values():
        if t['group']:
            by[t['group']].append(t)
    hist=defaultdict(lambda:[[] for _ in range(4)])
    records=[]
    for j,g in enumerate(sorted(by,key=lambda g:sha(('r14/'+g).encode()))):
        d=by[g][0]['domain']
        def predict(k):
            return [(sum(h)+1)/(len(h)+F(2)) for h in hist[k]]
        p,q=predict('all'),predict(d)
        a,b=best(p),best(q)
        m=[value(x) for x in combine([row(t) for t in by[g]])]
        if j>=16 and a!=b:
            # On a fixed list of disagreement requests, use forecasts stored before each reveal.
            s=F(round((p[a]+q[b])*1024),1024)
            variance=sum(sum((v-z)**2 for v in [F(0),F(1),*samples])/(len(samples)+2)
                         for z,samples in [(p[a],hist['all'][a]),(q[b],hist[d][b])])
            weight=m[a]+m[b]-s
            records.append((weight,m[b]-m[a],variance,abs(s-F(3,4)),len(records)))
        arm=int(sha(('logging/'+g).encode()),16)%4
        for k in ['all',d]:
            hist[k][arm].append(m[arm])
    assert len(records)==26
    assert all((x*UNIT).denominator==1 and (y*UNIT).denominator==1 for x,y,*_ in records)
    center=int(sum(r[1] for r in records)*UNIT)
    assert F(center,71*UNIT)==F(8009,727040)
    out={}
    for name,key in [('order',lambda r:-r[4]),('history_variance',lambda r:r[2]),
                     ('range_risk',lambda r:r[3]),('oracle',lambda r:abs(r[0]))]:
        weights=[int(row[0]*UNIT) for row in sorted(records,key=key,reverse=True)]
        out[name]={k:paths(weights[k:],center) for k in (0,6,13,19,22,24,25,26)}
        out[name]['first_all_positive']=next(i for i in range(27) if sum(map(abs,weights[i:]))<center)
        assert out[name][0]['nonpositive']==json.loads((D/'one.json').read_text())['arms']['history']['strict_wrong_sign']
    return out


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(run(),sort_keys=False,indent=2))
