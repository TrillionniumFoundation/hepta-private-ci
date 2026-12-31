"""Interventions and a zero-margin counterexample when external elapsed is not fixed."""
from pathlib import Path
import sys,math,json,hashlib
HERE=Path(__file__).resolve().parent

def run(base,out):
    sys.path[:0]=[str(HERE),str(Path(base).resolve())]
    import aut_core as c
    import numpy as np
    cfg,core,w=c.base(4)
    core['blocks.0.time.bias'][1]=1
    core['blocks.0.out.weight'][2,0]=1
    core['blocks.0.out.weight'][2,1]=-1
    w[c.START,2]=-1
    w[c.START,4]=1
    w[c.START,5]=-1
    model=c.Stem(cfg,core,w,[1.],[1.],contract='alternating-external-time')
    dt=.05+.95/(1+math.exp(-1))
    d=math.exp(-.75*dt)
    rho=(1-math.exp(-6))/(1-math.exp(-6)/(d*d))
    records={}
    for policy in ('alternate','one','zero'):
        s=None
        v=[]
        z=[]
        for t in range(256):
            elapsed=(6. if t%2==0 else 0.)if policy=='alternate'else float(policy=='one')
            y,s,f=model.step(np.zeros(32),s,elapsed=elapsed)
            v.append(float(y[c.START]))
            z.append(float(s.boundary[0,0]-s.boundary[0,1]))
        changes=[i+1 for i in range(1,len(v))if (v[i]>0)!=(v[i-1]>0)]
        records[policy]=dict(num_changes=len(changes),last_switch=changes[-1]if changes else None,
                  final=v[-1],steps_20_to_29=v[19:29],
                  settled=len(set(v[-32:]))==1,last_gap=z[-1])
    c.require(rho<1.5<rho/d and records['alternate']['num_changes']>=35)
    result=dict(identity=model.identity,tail_decay=d,limiting_ratios=[rho,rho/d],records=records)
    out=Path(out)
    out.mkdir(exist_ok=True)
    raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    (out/'aut_zero.json').write_bytes(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest(),result)

if __name__=='__main__':run(*sys.argv[1:])
