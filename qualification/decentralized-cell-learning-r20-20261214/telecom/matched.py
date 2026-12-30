"""Post-hoc speed comparison restricted to Boolean-equivalent functions."""
import run
import argparse,json
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import numpy as np
from world import Suite
from shift import training
from sieve import train
from sparse_bp import train_bp, cube

def clock():
    return perf_counter_ns(),process_time_ns()

def study(repo):
    s=Suite(repo)
    start=clock()
    x,y=training(s,True)
    common=[a-b for a,b in zip(clock(),start)]
    truth=train(x,y)
    def fit(n):return train_bp(x,y,'given',n,truth)
    def equivalent(w):return cube(w,truth)==[0]*14
    first=next(t for t in range(1,129) if equivalent(fit(t)))
    # This is a favorable lower-cost BP control. Charge neither the masks
    # supplied by the discrete solver nor the search for a good step count.
    funcs=dict(solve=lambda:train(x,y),bp128=lambda:fit(128),bp_first=lambda:fit(first))
    times={k:[] for k in funcs}
    rng=np.random.default_rng(83454)
    for i in range(52):
        for k in rng.permutation(list(funcs)):
            start=clock()
            w=funcs[k]()
            taken=[a-b for a,b in zip(clock(),start)]
            assert equivalent(w)
            if i:times[k].append(taken)
    summary={}
    for mode in ('bp128','bp_first'):
        z=np.array(times[mode],float)
        a=np.array(times['solve'],float)
        summary[mode]=dict(wins=(a<z).sum(0).tolist(),median_ms=(np.median(z,axis=0)/1e6).tolist(),
                 paired_median_fit_ratio=np.median(z/a,axis=0).tolist(),
                 paired_median_shared_plus_fit_ratio=np.median((z+common)/(a+common),axis=0).tolist())
    return dict(common_ns=common,first=first,rows=len(x),ns=times,summary=summary,
           solve_ms=(np.median(times['solve'],axis=0)/1e6).tolist())

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    result=study(a.repo)
    a.out.write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
    print(result['first'],result['solve_ms'],result['summary'])
