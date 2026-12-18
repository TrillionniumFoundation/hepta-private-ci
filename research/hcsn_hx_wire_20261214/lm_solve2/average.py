"""Local natural-gradient estimates with variance reduction by tail averaging."""
from local import (mixer, roll, local_gradient, initial_metric, step, train, data,
                   initialize, clock, np, B, Path, sys)
import json

def estimate(op,tag,reader,rows,seed,rounds,eta,out,reg,outreg,beta=0.,tail=16,batch=64,via_wire=False,trust=None):
    p=initialize(rows)
    rng=np.random.default_rng(seed*173)
    starts=rng.permutation(len(rows))
    f=tuple(np.concatenate(x) for x in zip(*[
        roll(op,tag,p,rows[starts[j*B:(j+1)*B]],via_wire) for j in range(4)]))
    metrics=initial_metric(op,p,f,reg,outreg)
    avg={k:np.zeros_like(v) for k,v in p.items()}
    for i in range(rounds):
        if i:
            start=4*B+batch*(i-1)
            f=roll(op,tag,p,rows[starts[start:start+batch]],via_wire)
        g=local_gradient(op,p,f)
        if not i:
            velocity=[v.copy() for v in g]
        else:
            for v,grad in zip(velocity,g):
                v*=beta
                v+=(1-beta)*grad
        factor=1-.85*(i/(rounds-1))**2
        step(p,metrics,velocity,eta*factor,out*factor,trust)
        if i>=rounds-tail:
            for k,v in p.items():
                avg[k]+=v/tail
    return avg,p


GRID=[
    (64,.24,.15,.002,.0002,.0),
    (64,.35,.25,.003,.0005,.0),
    (64,.38,.55,.004,.001,.0),
    (64,.55,.7,.006,.002,.0),
    (64,.32,.45,.003,.0006,.55),
    (64,.36,.35,.004,.0005,.7),
    (64,.5,.5,.005,.0008,.75),
    (64,.4,.9,.005,.001,.8),
    (64,.55,.75,.003,.001,.55),
    (64,.35,.4,.002,.0004,.75),
]


if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,tag,reader=mixer("put")
    results=[]
    for setting in GRID:
        start=clock()
        p,final=estimate(op,tag,reader,rows,13,*setting)
        v,_=train.evaluate(op,reader,p,valid)
        time=clock()-start
        last,_=train.evaluate(op,reader,final,valid)
        obj=dict(settings=setting,val=v.mean(),final=last.mean(),cpu_s=time)
        print(obj,flush=True)
        results.append(obj)
        Path(sys.argv[2]).write_text(json.dumps(results,indent=2)+"\n")
