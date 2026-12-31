"""Replay the archived sources. Use small samples for instrumentation or all 384 paired episodes."""
from clock_draw import save
from clock_fast import vectors
from hcsn.clock_organ_20261230.qualify import episode_pair,scenarios
from hcsn.clock_organ_20261230.model import ClockOrgan
import numpy as np
def check(d,count=16):
    names=['hcsn_mix','ewma_mix','unknown_bayes','last','majority']
    total=dict.fromkeys(names,0);errors={};flips=dict.fromkeys(names,0)
    def diff(name,a,b):
        m=float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
        errors[name]=max(errors.get(name,0.),m)
    n=0;calls=0
    for spec in scenarios():
        z=[row for i in range(count)for row in episode_pair(spec,i)]
        x=np.stack([r['observations']for r in z])
        p=vectors(x,history=True)
        organ=ClockOrgan()
        for i,row in enumerate(z):
            if i:
                organ=ClockOrgan()
            for j,u in enumerate(row['inputs'][:-1]):
                organ.predict();organ.observe(u)
                diff('margins',organ.margins,p['trace'][i,j])
            res=organ.terminal_query()
            for k,name in enumerate(['fast','slow']):
                for key,field in [('a','ready'),('b','boundary'),('memory','memory')]:
                    diff(key,getattr(organ.states[name],field).reshape(-1),p[key][i,k])
            diff('gate',res['hcsn_weights'],p['wh'][i])
            for name in names:
                score=res['scores'][name]
                diff(name,score,p[name][i])
                total[name]+=int((score>0)==(row['truth'][-1]>0))
                flips[name]+=int((score>0)!=(p[name][i]>0))
            n+=1;calls+=res['actual_forward_calls']
        print(spec['index'],n,total,flush=True)
    save(d,'check.json',dict(n=n,core_steps=calls,correct=total,max_errors=errors,
        sign_changes=flips,all_exact_states=all(errors[k]==0. for k in ['a','b','memory'])))
