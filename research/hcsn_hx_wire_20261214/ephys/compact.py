"""Plateau reset. Same outer split and parameter search, guarded derivative check."""
import json
import sys
import numpy as np
import benchmark as b
from sensitivity import compute
from shifts import build,reduce

def main(folder=None):
    x,y=b.data(folder)
    f=b.build()
    refit=build()
    offset=np.random.default_rng(1983).integers(0,2000,(1024,5),dtype=np.int32)
    offset[0]=0
    rows,tests,names={},[],[]
    for model,kind in (("A","hx"),("B","hx"),("A","leak"),("A","no_put"),("B","no_put")):
        for eps in (1.e-4,1.e-7):
            tag=f"{model}_{kind}_{eps}"
            e,p=b.simulate(f,x,model,kind,(1.,eps),True)
            row=b.test(y,e,p)
            stats=np.empty((len(offset),5,5),np.int32)
            refit(e,len(p),y.astype(np.int32),len(y),offset,len(offset),stats)
            assert stats[0,:,4].tolist()==row["selected"]
            if kind=="hx" and eps==1.e-7:
                names.append(tag)
                tests.append(stats)
            def held(a):
                return np.concatenate([a[j*b.L:(j+1)*b.L,j] for j in range(5)])
            pred,z,d,maxs=compute(model,kind,x,row["params"],compact=True)
            replay=b.foldscore(y,held(pred),40).tolist()
            match=replay==row["folds"]
            band=((z<0)&(z>-eps)).sum(axis=0)
            r=dict(row,match=match,control=reduce([stats],[tag]),
                   max_slope=float(maxs.max()),transitions=band.tolist(),
                   tangent=np.quantile(abs(held(d)),[.5,.99,1]).tolist())
            if np.all(band==0):
                assert match and maxs.max()<=1.
            if eps==1.e-7:
                errors={}
                for frac in (.98,.995,1.005,1.02):
                    ev,_=b.simulate(f,frac*x,model,kind,(1.,eps),True)
                    errors[str(frac)]=b.metrics(b.foldscore(y,held(ev[row["selected"]].T),40).sum(0))
                r["gain"]=errors
            rows[tag]=r
    return dict(models=rows,pooled=reduce(tests,names))

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),separators=(",",":"),allow_nan=False))
