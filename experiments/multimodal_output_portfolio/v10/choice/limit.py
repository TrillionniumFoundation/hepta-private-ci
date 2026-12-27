"""Tangent bound and three-signal sufficiency for pooled, perfectly correlated blocks."""
from exposure import solve,value
from belief import law,OPEN,TREES,tables,BITS,np,json
from pathlib import Path


def limit():
    p,w=law()
    _,all_losses=tables(w)
    pool=json.loads(Path(__file__).with_name("pool_results.json").read_text())
    result=[]
    for prob,weights,L,r in zip(p,w,all_losses,pool,strict=True):
        tiny=int(weights.argmin())
        full=[]
        for i in range(4):
            q=OPEN[TREES[OPEN,0]==i]
            route=L[q].min(0)
            full.append(route)
            for pattern in range(16):
                states=np.arange(16)&~(1<<(3-tiny))==pattern
                if not states.any():
                    continue
                # One action optimal at all states with these three public coordinates.
                assert np.any((np.abs(L[q][:,states]-route[states])<1.e-12).all(1))
        full=np.array(full)
        a,gap,v=solve(prob,full)
        plan=[]
        for n in (4,8,32,128,512):
            # Reserve a single block each to sense the three highest-importance heads.
            raw=(n-3)*a
            counts=raw.astype(int)
            missing=n-3-counts.sum()
            counts[np.argsort(counts-raw)[:missing]]+=1
            counts+=np.arange(4)!=tiny
            assert counts.sum()==n and np.sum(counts>0)>=3
            ce=value(prob,full,counts/n)[0]
            assert ce<=v+5/n+1.e-10
            plan.append([n,counts.tolist(),ce])
        for n in ("1","2","4","8"):
            assert r[n][4][0]>=v-1.e-8 and abs(r[n][4][0]-r[n][3][0])<1.e-9
        assert plan[0][2]>=r["4"][-1][0]-1.e-9
        assert plan[1][2]>=r["8"][-1][0]-1.e-9
        result.append(dict(omitted=tiny,allocation=a.tolist(),gap=gap,lower=v-gap,upper=v,plan=plan))
    return result


if __name__=="__main__":
    print(json.dumps(limit(),indent=2,allow_nan=False))
