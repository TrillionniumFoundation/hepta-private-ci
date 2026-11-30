"""Single-thread CPU costs for addressed updates and 120 new queries at frozen features."""
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import cho_factor,cho_solve

from run import EYE,HERE,LAMBDA,unit

def timing(fn,repeats):
    fn()
    a=[]
    for _ in range(repeats):
        t=time.perf_counter_ns();fn();a.append((time.perf_counter_ns()-t)/1.e6)
    return {'median_ms':float(np.median(a)),'p10_ms':float(np.quantile(a,.1)),'p90_ms':float(np.quantile(a,.9))}

def main():
    with np.load(HERE/'parent_outputs.npz') as f:
        speech=unit(f['speech_american_put_rbf71']);image=unit(f['vision_american_put_rbf71'])
    rng=np.random.default_rng(51395);out={}
    for samples in [10,40,400,4000]:
        ids=rng.choice(len(speech),samples,replace=samples>len(speech))
        k=speech[ids];q=image[rng.choice(len(image),120,replace=False)]
        y=EYE[rng.integers(0,10,len(k))];ix=rng.choice(len(y),3,replace=False)
        newy=y.copy();newy[ix]=np.roll(y[ix],1,axis=1)
        gram=cho_factor(k.T@k+LAMBDA*EYE)
        w=cho_solve(gram,k.T@y)
        delta=newy[ix]-y[ix]
        def direct():
            return q@(w+cho_solve(gram,k[ix].T@delta))
        def refit():
            return q@np.linalg.solve(k.T@k+LAMBDA*EYE,k.T@newy)
        def attention():
            score=q@k.T/.1
            wts=np.exp(score-score.max(1)[:,None])
            return (wts@newy)/wts.sum(1)[:,None]
        def initial():
            g=cho_factor(k.T@k+LAMBDA*EYE)
            return cho_solve(g,k.T@y)
        discrepancy=float(np.max(abs(direct()-refit())))
        assert discrepancy<5e-12
        out[samples]=dict(support=samples,changed=3,queries=120,samples_with_replacement=samples>len(speech),
            discrepancy=discrepancy,write_query=timing(direct,50),full_refit_query=timing(refit,50),
            attention_query=timing(attention,50),initial_fit=timing(initial,50))
    (HERE/'cost.json').write_text(json.dumps(out,indent=2)+'\n')
    print([(n,[round(r[m]['median_ms'],4) for m in ('write_query','full_refit_query','attention_query','initial_fit')]) for n,r in out.items()])
if __name__=='__main__':
    main()
