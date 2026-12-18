"""Paired timing of all heads. Each block sweeps all 16 distinct design/scope pairs per lambda."""
from source import *
import integer as it, certified as cert, timer
import numpy as np,platform
def main():
    m,t,z,data,groups,budget=load()
    pairs=[]
    for g in groups:
        for n in [264,200]:
            K,D,_=it.moments(z[g[0]]['features'],data[:,3],n)
            pairs.append((K,D))
    def plain(K,D,r):
        return it.solve64(*it.rounded(K,D,r))
    def refine(K,D,r):
        H,b=it.rounded(K,D,r)
        w=it.solve64(H,b)
        return it.refine(H,w,it.residual(it.system(K,D,r),D,w))
    heads={'float':plain,'refine':refine,'proved':lambda K,D,r:cert.checked(K,D,r)[0],
           'bareiss':lambda K,D,r:it.bareiss(it.system(K,D,r))[0]}
    results={}
    for reg in REGS:
        r=float(reg)
        def trial(f):return [f(K,D,r) for K,D in pairs]
        def call(f):return lambda:trial(f)
        assert all(a.tobytes()==b.tobytes() for a,b in zip(trial(heads['bareiss']),trial(heads['proved']),strict=True))
        costs=timer.clock({name:call(f) for name,f in heads.items()})
        per_head={k:c['wall_us']['median']/len(pairs) for k,c in costs.items()}
        print(reg,{k:round(v,2) for k,v in per_head.items()},'%.2fx'%(per_head['bareiss']/per_head['proved']),flush=True)
        results[reg]=dict(costs=costs,median_per_head_us=per_head)
    if '--save-timing' in sys.argv:
        store('PAIRED.json',dict(python=platform.python_version(),arch=platform.machine(),numpy=np.__version__,
              assumed_workers=1,blocks=13,seed=202612104379,designs_per_block=len(pairs),
              trace_sha256=m['trace_sha256'],runs=results))
if __name__=='__main__':main()
