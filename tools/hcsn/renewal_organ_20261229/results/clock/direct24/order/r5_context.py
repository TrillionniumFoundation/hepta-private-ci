"""Removing a prior sign and enlarging the visible history are two different controls."""
from pathlib import Path
import sys,json
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_direct as d
import r4_exact as r
from r4_verify import out
def extended(bits,mix):
    labels=(0,1,2,4)
    V=[]
    for j in labels:
        law=r.LAWS[j]
        V.append((d.shrink(r.prefix(law)),d.suffix(law,bits)[2]))
    totals=[0]*4
    for k in V[0][0]:
        for q in V[0][1]:
            cells=[r.contribution(p[k],g[q])for p,g in V]
            neg=sum(w*(a-b)for (a,b),w in zip(cells,mix))
            for j,(a,b)in enumerate(cells):
                totals[j]+=a if neg>0 else b
    score=[F(x,2*r.DEN)for x in totals]
    old=json.loads((HERE/'r5_proof.json').read_bytes())['scores_1e9']
    bounds=[]
    for a,j in zip(score,labels):
        l,h=old[j]['old']
        bounds.append(out((a-F(h,10**9),a-F(l,10**9))))
    return dict(bits=bits,mix=mix,absolute=[out((a,a))for a in score],delta=bounds)
if __name__=='__main__':
    print(json.dumps([extended(k,(20,640,2,10))for k in(4,5,6,7)],sort_keys=True,indent=1))
