"""Exact finite round-work tradeoff on seven synthetic binary coordinates."""
from itertools import product,combinations
from pathlib import Path
from collections import Counter
import json

def decode(k,rounds,ask):
    if rounds==2 and k==1:
        first=ask([[(i,1)] for i in range(7)]*2)
        X=first[:7]
        bad=[i for i in range(7) if X[i]!=first[i+7]]
        if bad:
            j,=bad
            X[j]=ask([[(j,1)]])[0]
        return X
    X=ask([[(i,1)] for i in range(7)])
    def group(js):return [(j,X[j]) for j in js]
    if rounds==2:
        if k==2:cols=[(i,(i+1)%7) for i in range(7)]
        elif k==3:cols=[(i,(i+1)%5) for i in range(5)]+[(0,2),(1,3)]
        else:cols=list(combinations(range(4),2))+[(0,1,2)]
        y=ask([group([i for i,c in enumerate(cols) if a in c]) for a in range(1+max(map(max,cols)))])
        syndrome={a for a,b in enumerate(y) if not b}
        if len(syndrome)>=2:
            idx,=[i for i,c in enumerate(cols) if syndrome==set(c)]
            X[idx]^=1
        return X
    if k==1:
        y=ask([group([i]) for i in range(7)])
        bad=[i for i in range(7) if not y[i]]
        if bad:
            j,=bad
            X[j]=ask([[(j,1)]])[0]
        return X
    # Three rounds; posterior tests are simultaneous within the third.
    m=min(k,3)
    y=ask([group(range(j,j+m)) for j in range(0,6,m)])
    fail=[i for i,v in enumerate(y) if not v]
    if not fail:
        if not any(ask([group([6]),group([6])])):X[6]^=1
    else:
        j,=fail
        ids=list(range(j*m,(j+1)*m))
        a,b=ask([group(ids[::2]),group(ids[1:])])
        if not a and not b:
            assert m==3
            X[ids[2]]^=1
        elif not a:X[ids[0]]^=1
        elif not b:X[ids[1]]^=1
    return X

def test(k,R):
    cap={2:[15,14,12,11,11,11,11],3:[15,12,11,11,11,11,11]}[R][k-1]
    counts=Counter()
    for x in product((0,1),repeat=7):
        for flip in range(-1,cap):
            used=[]
            def batch(Q):
                start=sum(used)
                used.append(len(Q))
                out=[]
                for n,req in enumerate(Q):
                    assert 1<=len(req)<=k and len({i for i,v in req})==len(req)
                    out.append(int(all(x[i]==v for i,v in req))^int(n+start==flip))
                return out
            result=decode(k,R,batch)
            assert list(x)==result and len(used)<=R and sum(used)<=cap
            if flip<sum(used):counts[str(used)]+=1
    return dict(k=k,round_cap=R,questions=cap,paths=sum(counts.values()),batches=counts)
if __name__=='__main__':
    res=[test(k,r) for k in range(1,8) for r in [2,3]]
    print(sum(z['paths'] for z in res))
    Path(__file__).with_name('ROUNDS.json').write_text(json.dumps(res,indent=1)+'\n')
