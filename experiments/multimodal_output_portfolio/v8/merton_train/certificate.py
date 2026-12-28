"""Strict local rank at theta=0 from the existing integer comparison curves."""
from fractions import Fraction as R
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'merton'))
import flow


def certify():
    trace=json.loads((Path(flow.__file__).parent/'flow.json').read_bytes())
    steps=trace['steps']
    assert steps==4096 and trace['value_scale']==flow.U
    lo=hi=flow.START
    # lambda_01+J_01*a >= .199 for all a; denominators here are 1000.
    jump=flow.JUMP[0][1]
    edge=(20*flow.RATES[0][1]+sum(jump)+16*min(jump))*R(1,2000)
    assert edge==R(199,1000) and flow.RATES[0][1]==24
    D=[R(max(mu)+sum(rates),100) for mu,rates in zip(flow.RET,flow.RATES)]
    lower=[(1-c)/3 for c in D]
    assert all(w>0 for w in lower)
    gap=[]
    minimum=list(lo)
    for k in range(steps+1):
        gap.append(199*lo[1]-240*hi[0])
        minimum=list(map(min,minimum,lo))
        assert gap[-1]>0 and all(a<=b for a,b in zip(lo,hi))
        if k==steps:
            break
        actions=tuple(flow.shares(i,[x+y for x,y in zip(lo,hi)]) for i in range(3))
        lo=flow.advance(lo,actions,steps,-1,True)
        hi=flow.advance(hi,actions,steps,1,True)
    assert list(lo)==trace['results']['optimal']['low']
    assert list(hi)==trace['results']['optimal']['high']
    m=[R(u,flow.U) for u in minimum]
    upper=R(sum(hi),3*flow.U)
    jump_gap=R(min(gap),1000*flow.U)
    # Strict component bounds on the base-value derivative for feature 1.
    k=[(1-R(3*hi[0],sum(lo)))/2,
       (R(3*lo[1],sum(hi))-1)/2,
       R(15,100),
       R(22,100)*m[0]*lower[0]/(20*upper),
       R(65,100)*jump_gap*lower[0]/upper,
       R(8,100)*m[0]*lower[1]/(20*upper),
       R(65,200)*R(min(flow.DIAG[2]),400)*m[2]*lower[2]/upper,
       R(1,5)*R(flow.START[1],flow.U)*lower[1]/upper]
    assert min(k)>0
    X=[(a,b,c,d,a*c,a*d,b*c,b*d) for a,b,c,d in product((-1,1),repeat=4)]
    assert all(sum(row[i]*row[j] for row in X)==16*int(i==j)
               for i in range(8) for j in range(8))
    bound=4*min(k)
    return dict(segments=steps,minimum_gap=str(jump_gap),minimum_node=gap.index(min(gap)),
                minimum_states=list(map(str,m)),transition_lower=list(map(str,lower)),
                direction_lower=list(map(str,k)),sign=[1,-1,1,1,-1,-1,-1,-1],
                singular_lower=str(bound),decimal=float(bound))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(certify(),indent=2))
