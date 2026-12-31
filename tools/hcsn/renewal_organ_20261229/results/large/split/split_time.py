"""Synthetic CPU timing for one 1024-wide token. No large model or task inputs."""
from pathlib import Path
import sys, json, time, statistics
import numpy as np
sys.path[:0]=[str(Path(__file__).parent),str(Path(sys.argv[1]).resolve().parent)]
from split_cell import pulse, initial, step, weights, pack, raw9
from hcsn.leased_stem_20261230.model import affine_coefficients

def main(out):
    # Reuse one matrix to bound allocated memory. This can favor baseline caching.
    W=np.random.default_rng(50487).uniform(-.01,.01,(1024,1024)).astype('f4')
    t=weights(np.random.default_rng(434).choice([-1.,1.],(512,16)))
    code=pack(t)
    h=np.linspace(-.2,.2,1024)
    y=np.array([.75,0.,.5,.5,.75,0.,.5,.5,.75])
    def tail():
        u=h/np.sqrt(np.mean(h*h)+1e-6)
        drive=W@u
        time0=W@u
        gate=W@u
        q=affine_coefficients(drive,time0,.05,1.)
        b=q['db']*.5+q['g']*.5+q['rb']
        a=q['da']*.5+q['ra']
        mixed=6*(b-.375)/(1+np.exp(-gate))
        return h+(W@mixed)/np.sqrt(24),a,b
    def branch(k,table):
        state=initial(k)
        return lambda:step(k,state,pulse(raw9(y)),table)
    timings={}
    for name,fn in [('four_1024_matvec_shape',tail),('dense',branch('dense',t)),('fold',branch('fold',code)),
                    ('tiny',branch('tiny',code)),('pulse_only',lambda:pulse(raw9(y)))]:
        fn()
        samples=[]
        for i in range(5):
            start=time.process_time_ns()
            for j in range(24):fn()
            samples.append((time.process_time_ns()-start)/24e3)
        timings[name]=dict(median_cpu_us=round(statistics.median(samples),3),
                           min_cpu_us=round(min(samples),3),max_cpu_us=round(max(samples),3))
    out=Path(out)
    out.mkdir(exist_ok=True)
    (out/'split_times.json').write_text(json.dumps(timings,sort_keys=True,indent=2)+'\n')
    print(timings)
if __name__=='__main__':main(sys.argv[2])
