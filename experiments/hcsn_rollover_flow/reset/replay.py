"""Matched 120-step tests. Actual h is sensed with error, no perfect state overwrites."""
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from implicit.cell import R0, step, preactivation
from overwrite.replay import norm
from reset.policy import STEPS,command


def trials():
    rng=np.random.default_rng(841996)
    start=np.array(list(product([-.56,.56],[-.002,.364],*([[-1.,1.]]*5))))
    # Include each startup phase of a deterministic valid launch.
    s,h=0.,float(R0)
    phases=[]
    for i in range(254):
        s,h=step(s,h,-.5 if i==0 else 0.,.45,1.)
        phases.append([s,h,0.,0.,0.,0.,0.])
    tail=np.zeros((4096,7))
    tail[:,0]=rng.uniform(-.56,.56,len(tail))
    tail[:,1]=rng.uniform(-.002,.364,len(tail))
    records=np.vstack([start,phases,tail])
    lane=slice(len(start),len(start)+len(phases))
    s,h=records[:,:2].T
    slow_s,slow_h=s.copy(),h.copy()
    peak,active=0.,0.
    for t in range(STEPS):
        errors=records[:,2:].copy()
        errors[len(start):]=rng.choice([-1.,1.],size=errors[len(start):].shape)
        a,b,c,d,e=errors.T
        obs=s+1.e-6*a
        estimate=h+1.e-5*b
        proposed=command(t,obs,estimate)
        peak=max(peak,float(abs(proposed).max()))
        # Charge a small conversion allowance to the overall actuator budget.
        drive=.55*np.tanh(preactivation(proposed,1.))+1.999999e-6*c
        assert abs(drive-proposed).max()<2.e-6
        s,h=step(s,h,drive,.45,1.)
        s+=1.e-11*d
        h+=1.e-11*e
        active=max(active,float(abs(s).max()))
        # Paired reference only on the actual firing path. No 700-step claim on the larger box.
        raw=-.94*(slow_s[lane]+1.e-6*a[lane])
        drive=.55*np.tanh(preactivation(raw,1.))+4.e-7*c[lane]
        slow_s[lane],slow_h[lane]=step(slow_s[lane],slow_h[lane],drive,.45,1.)
        slow_s[lane]+=1.e-11*d[lane]
        slow_h[lane]+=1.e-11*e[lane]
    final=norm(s,h)
    old=norm(slow_s[lane],slow_h[lane])
    assert np.all(final<.000198) and peak<.478
    return dict(steps=STEPS,lanes=len(records),fixed_endpoint_signs=len(start),
                startup_and_return=len(phases),random=len(tail),peak_command=peak,
                peak_abs_s_after_first_step=active,final_max=float(final.max()),
                final_q99=float(np.quantile(final,.99)),
                actual_phases_above_limit=int(np.sum(final[lane]>=.0003)),
                reference_120_phases_above_limit=int(np.sum(old>=.0003)),
                reference_120_max=float(old.max()))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Requires enabled assertions")
    data=trials()
    dest=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        dest.write_text(json.dumps(data,indent=2)+"\n")
    else:
        saved=json.loads(dest.read_text())
        assert data.keys()==saved.keys()
        for key,value in data.items():
            assert abs(value-saved[key])<1.e-10
    print(json.dumps(data,sort_keys=True))
