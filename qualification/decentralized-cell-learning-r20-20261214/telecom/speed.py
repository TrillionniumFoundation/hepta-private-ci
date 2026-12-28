"""Re-time screened and enumerated models against the same gradient baselines."""
import run
import json, platform, argparse, sys
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import numpy as np
import bitfit,sieve
from compare import bp,ridge,predict
from world import Suite
from shift import training

def main(repo,output):
    checks=sieve.oracle_check()
    s=Suite(repo)
    wall,cpu=perf_counter_ns(),process_time_ns()
    x,y=training(s,True)
    common=[perf_counter_ns()-wall,process_time_ns()-cpu]
    funcs={'screen':lambda:[sieve.train(x,y)],'enumerate':lambda:[bitfit.train(x,y)],'ridge':lambda:ridge(x,y)}
    for width in [0,32]:
        for steps in [8,32,128,512]:
            funcs[f'bp{width}_{steps}']=lambda a=width,b=steps:bp(x,y,a,b,17)
    res={k:[] for k in funcs}
    rng=np.random.default_rng(964)
    ref=funcs['enumerate']()[0]
    err={}
    for i in range(22):
        for name in rng.permutation(list(funcs)):
            w0,c0=perf_counter_ns(),process_time_ns()
            model=funcs[name]()
            cpu=process_time_ns()-c0
            wall=perf_counter_ns()-w0
            if name in ('screen','enumerate'):assert np.array_equal(model[0],ref)
            e=int(((predict(model,x)>0)!=y).sum())
            assert err.setdefault(str(name),e)==e
            if i:res[name].append([wall,cpu])
    result=dict(common_ns=common,paired_ns=res,errors=err,oracle=checks,
                python=sys.version.split()[0],numpy=np.__version__,arch=platform.machine(),
                doubled_weights=ref.tolist())
    output.mkdir(parents=True,exist_ok=True)
    (output/'speed.json').write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
    print({k:list(np.median(v,axis=0)/1e6) for k,v in res.items()})
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('output',type=Path)
    a=p.parse_args()
    main(a.repo,a.output)
