"""Matched single-read cost for a classifier committed to waiting all eight segments."""
import argparse
from pathlib import Path
import time
import numpy as np
from adaptive.fit import save
from flow.paired import load
from .model import HERE,ENCODERS,HEADS,encoder,Stream,apply,fit_head,T


def describe(x,mode,layers):
    s=Stream(mode,layers,len(x))
    for j in range(T):
        z=s.step(x[:,j])
    return z


def run(root,out):
    x,y,who,n,t=load(root,'har',13)
    ids=np.random.default_rng(879).choice(len(x)-t,256,replace=False)
    xx=x[t:][ids]
    records=[]
    for m in ENCODERS:
        layers,_=encoder(x[:n],y[:n],m)
        f=describe(x[:t],m,layers)
        for h in (HEADS if m!='linear' else HEADS[:1]):
            pen,w=fit_head(f[:n],y[:n],f[n:],y[n:t],h)
            reference=apply(describe(x[t:],m,layers),w)
            for batch,count in ((1,32),(64,256)):
                timings=[]
                for rep in range(4):
                    start=time.process_time()
                    values=[apply(describe(xx[j:j+batch],m,layers),w) for j in range(0,count,batch)]
                    elapsed=time.process_time()-start
                    if rep:
                        timings.append(elapsed*1000/count)
                    else:
                        np.testing.assert_allclose(np.vstack(values),reference[ids[:count]],atol=2.e-7,rtol=0.)
                records.append(dict(model=m+'/'+h,batch=batch,windows=count,steps=T,
                       correct=np.sum(reference.argmax(1)==y[t:].argmax(1)),
                       cpu_ms=np.median(timings),cpu_min=min(timings),cpu_max=max(timings)))
    save(out/'endpoint.csv',records)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output)
