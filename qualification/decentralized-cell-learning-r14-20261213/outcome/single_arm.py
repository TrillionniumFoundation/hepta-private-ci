"""Can one outcome per disagreement estimate an adaptive routing gain without full feedback?"""
from collections import defaultdict
from fractions import Fraction as F
import json
import numpy as np
from replay import D, sha, row, value, best, combine, mean

UNIT=61440


def evaluate():
    archive=json.loads((D/'panel.json').read_text())['tasks']
    groups=defaultdict(list)
    for t in archive.values():
        if t['group']:
            groups[t['group']].append(t)
    order=sorted(groups,key=lambda g:sha(('r14/'+g).encode()))
    # Draw one random teacher per group to update both policies. Audit randomization
    # is subsequent and independent and never fed into training.
    sums=defaultdict(lambda:[F(0)]*4)
    counts=defaultdict(lambda:[0]*4)
    rows=[]
    records={}
    for i,g in enumerate(order):
        ts=groups[g]
        d=ts[0]['domain']
        def prediction(k):
            return [(z+1)/(n+2) for z,n in zip(sums[k],counts[k])]
        v=prediction('all')
        w=prediction(d)
        a,b=best(v),best(w)
        outcome=combine([row(t) for t in ts])
        if i>=16:
            x,y=map(value,(outcome[a],outcome[b]))
            records[g]=(x,y,a,b)
            if a!=b:
                # Pre-decision predictions for the two arms.
                rows.append((x,y,v[a]+w[b]))
        assigned=int(sha(('logging/'+g).encode()),16)%4
        for k in ('all',d):
            counts[k][assigned]+=1
            sums[k][assigned]+=value(outcome[assigned])
    n=len(records)
    gain=sum(y-x for x,y,_,_ in records.values())/n
    assert n==71 and gain==sum(y-x for x,y,_ in rows)/n
    assert all((x*UNIT).denominator==1 and (y*UNIT).denominator==1 for x,y,_ in rows)
    out=dict(groups=n,disagreements=len(rows),extra_evaluations=len(rows),
             mean_gain=str(gain),numerical_gain=float(gain),arms={},observational={})
    # If only parent observations are available, the candidate's value on disagreements
    # may be anywhere in the bounded interval. This is a sharp rectangular relaxation.
    out['observational']['parent_only']=[float(sum(endpoint-x for x,_,_ in rows)/n)
                                         for endpoint in (F(-1,4),F(1))]
    # A transparent control ignores historical forecasts. Common range [-1/4,1].
    for key,z in [('raw',[F(0)]*len(rows)),('midrange',[F(3,4)]*len(rows)),
                  ('history',[z for x,y,z in rows])]:
        # 1/1024 grid; rounding targets only the nuisance estimate, not the gain.
        z=[F(round(q*1024),1024) for q in z]
        noise=[x+y-s for (x,y,_),s in zip(rows,z)]
        assert all(((2*y-s)+(s-2*x))/2==y-x for (x,y,_),s in zip(rows,z))
        assert all((q*UNIT).denominator==1 for q in noise)
        variance=sum(q*q for q in noise)/(n*n)
        # Integer subset DP on possible Rademacher sums. Duplicated equal-valued
        # outcomes are counted at multiplicity. At most 2^62 paths on this fixture.
        assert len(rows)<=62
        weights=[abs(int(q*UNIT)) for q in noise]
        mass=np.ones(1,dtype=np.int64)
        for a in weights:
            nxt=np.zeros(len(mass)+2*a,dtype=np.int64)
            nxt[:len(mass)]+=mass
            nxt[2*a:]+=mass
            mass=nxt
        total=2**len(rows)
        assert mass.sum()==total
        center=int(gain*UNIT*n)
        assert F(center,UNIT*n)==gain
        zero=sum(weights)-center
        ties=int(mass[zero]) if 0<=zero<len(mass) else 0
        above=int(mass[max(0,zero+1):].sum())
        assert gain!=0
        opposite=above if gain<0 else total-above-ties
        out['arms'][key]=dict(sd=float(variance)**.5,variance=str(variance),
                              paths=total,strict_wrong_sign=opposite/total,tie=ties/total,
                              absolute_error_bound=float(sum(map(abs,noise))/n))
    return out


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(evaluate(),sort_keys=True,indent=2))
