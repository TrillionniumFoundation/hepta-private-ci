"""Weights and parent-aware bounds, no optimization library needed."""
from pathlib import Path
import sys,json,hashlib
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_preserve as p
import r6_joint as j
import r5_frontier as f
import r4_exact as r
WEIGHTS={'fast':[36990305,1000000000,1437257,0,0,986342,0,39117174],
         'ewma':[63072523,1000000000,2044678,0,0,248172313,0,155487774]}
def ceiling(rows,w):
    L,B,G,D,O,U=rows
    assert min(w)>=0 and w[1]>0
    # All unresolved mass is granted to the candidate separately in each inequality.
    upper=F(sum(max(0,t)for t in f.project(L,w)))
    upper+=w[0]*(B[0]+U[0]-F(81*r.DEN,100))
    upper+=w[1]*(B[1]+U[1])
    upper+=sum(w[k]*(G[k]+U[k])for k in (2,3))
    upper+=sum(w[4+k]*(F(O[k]+U[k],100)-D[k]) for k in range(4))
    z=upper/(w[1]*r.DEN)
    return dict(exact=str(z),upper=f.out((z,z))[1])
def check():
    if not __debug__:raise ValueError('assertions required')
    out={}
    for name,old,new in p.cases():
        signal=j.status(old,new,8)
        datasets=[j.mass(law,signal,8)for law in r.LAWS]
        rows=p.rows([datasets[k]for k in (0,1,2,4)])
        w=WEIGHTS[name]
        b=f.vote(rows[0],w)
        high=ceiling(rows,w)
        stats={}
        for law,data in zip(r.LAWS,datasets):
            z=j.stats(data,law[1],b)
            stats[law[0]]=z
            print(name,law[0],z['net'],z['absolute'],z['conditional'][1],file=sys.stderr,flush=True)
            assert z['net'][0]>(50000000 if law[0]in ('static','long')else 0)
            assert z['conditional'][1]<10000000
        assert stats['static']['absolute'][0]>=810000000
        assert high['upper']>=stats['markov']['absolute'][0]
        out[name]=dict(w=w,original_parent_stats=stats,markov_ceiling=high,
            sha256=hashlib.sha256(b).hexdigest(),u8_hex=b.hex())
        print(name,high,file=sys.stderr,flush=True)
    return out
if __name__=='__main__':print(json.dumps(check(),sort_keys=True,indent=1))
