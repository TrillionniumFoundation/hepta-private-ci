"""Independent check of the one-parameter sweep by enumeration and full branching."""
import json,sys
from random import Random
from pathlib import Path
from itertools import product
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from command_capacity import solve
from command_leader import sweep

def test(z,why):
    if not z:raise ValueError(why)
def hit(b,d,S,row):
    s,j=row
    x=[u+S*(v-w) for u,v,w in zip(s,d,b)]
    return x.index(max(x))==j

def audit():
    rnd=Random(58918913)
    totals=Counter()
    for m,Q,S in product((2,3,4),(1,2),(1,2,7)):
        box=list(product(range(-Q,Q+1),repeat=m))
        for trial in range(80):
            b=rnd.choice(box)
            cap=rnd.randint(0,2*Q) if trial%4==0 else 2*Q
            a=rnd.randrange(m)
            def item():
                s=[rnd.randint(-8*S,0) for _ in range(m)]
                j=rnd.choice([i for i in range(m) if i!=a])
                s[j]=0; s[a]=rnd.randint(0,4*S)
                j0,j1=sorted(range(m),key=lambda i:(-s[i],i))[:2]
                if j0!=a:
                    s[a]=1
                    j1=sorted(range(m),key=lambda i:(-s[i],i))[1]
                return s,j1
            p=[(item()[0],a) for _ in range(rnd.randint(0,5))]
            c=[item() for _ in range(12)]
            out=sweep(b,a,p,c,Q,S,radius=cap)
            z=solve(b,p,c,Q,S,radius=cap)
            feasible=[x for x in box if max(abs(u-v) for u,v in zip(x,b))<=cap and
                      all(hit(b,x,S,r) for r in p)]
            totals['box_visited']+=len(box)
            expect=[max(x[i]-x[a]-b[i]+b[a] for x in feasible) for i in range(m)]
            test(out['relative_cap']==expect,'relative caps')
            test(out['individual_ids']==z['individual_ids'],'singletons')
            test(out['lower']<=z['lower']==z['upper']<=out['upper'],'optimum bracket')
            test(all(hit(b,out['bias'],S,row) for row in p),'protection lost')
            test([i for i,row in enumerate(c) if hit(b,out['bias'],S,row)]==out['accepted'],'accepted')
            best=0
            for t in range(max(expect)+1):
                dx=[min(t,h) for h in expect]
                d=next((x for x in feasible if [u-x[a]-v+b[a] for u,v in zip(x,b)]==dx),None)
                test(d is not None,'threshold realization')
                real=[i for i,row in enumerate(c) if hit(b,d,S,row)]
                pred=[i for i,(l,h) in out['intervals'].items() if l<=t<=h]
                test(real==pred,'interval')
                best=max(best,len(real))
                totals['thresholds']+=1
            test(best==out['sweep_count'],'sweep optimum')
            totals['cases']+=1
            totals['family_below_global']+=int(best<z['lower'])
            totals['lower_below_global']+=int(out['lower']<z['lower'])
            totals['proven_by_sweep']+=int(out['optimal'])
            totals['singletons']+=out['individual']
            totals['max_joint']+=z['lower']
            totals['sweep_hits']+=out['sweep_count']
            totals['canonical_hits']+=out['lower']
    return dict(totals)

def counterexample():
    # An unconstrained third class is needlessly raised by the threshold.
    b=[0]*4;p=[([0,-6,-6,-1],0)]
    c=[([1,0,-6,-6],1),([0,-6,-1,0],3)]
    a=sweep(b,0,p,c,Q=6,S=1)
    z=solve(b,p,c,Q=6,S=1)
    test(a['sweep_count']==1 and z['lower']==2,'restricted counterexample')
    return dict(threshold_hits=a['sweep_count'],canonical_hits=a['lower'],optimal=z['lower'],bias=z['bias'])

if __name__=='__main__':
    print(json.dumps(dict(audit=audit(),counterexample=counterexample()),indent=1,sort_keys=True))
