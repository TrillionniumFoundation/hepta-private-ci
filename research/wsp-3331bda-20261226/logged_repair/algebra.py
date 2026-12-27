"""Post-hoc sign audit. No access to the held-out episode stream."""
from fractions import Fraction as F
import json
from pathlib import Path
import numpy as np

import editor
import run
import sim

def exact_margin(x,y):
    return sum((2*int(b)-1)*F(float(z)) for z,b in zip(x,y,strict=True))

def audit():
    saved=json.loads((run.HERE/'seal.json').read_bytes())
    sim.require(saved['root']==run.SEED and saved['blocks']==run.N and
                all(saved['programs'][name]==sim.sha((run.HERE/name).read_bytes())
                    for name in run.SCRIPTS),'sealed source')
    replay=editor.Replay(sim.VISIBLE)
    minimum=None
    min_step=1.
    cases=0
    zeros=0
    # Check both sensor hypotheses. This covers the selected branch a fortiori.
    for block in range(run.N):
        for case in range(8):
            records=run.logs(run.SEED,block,case,1,20)
            _,_,h,y=replay.features(records)
            for X in h:
                x=X@replay.w
                require=sim.require
                score=exact_margin(x,y)
                observed=float((2*y-1)@x)
                require(abs(observed)>1.e-8 and (observed>0)==(score>0),'orientation')
                # One gradient evaluation at the zero scalar has the same sign.
                _,grad=editor.logistic(x[:,None],y,np.zeros(1),np.zeros(1),0.)
                require((grad[0]<0)==(score>0),'initial gradient')
                minimum=abs(score) if minimum is None else min(minimum,abs(score))
                min_step=min(min_step,abs(float(grad[0])))
                cases+=1
                zeros+=int(score==0)
    return dict(code=sim.sha(Path(__file__).read_bytes()),seal=saved['proposals'],
                scoring_episodes_read=0,orientation_checks=cases,zero_contrasts=zeros,
                absolute_contrast_min=float(minimum),absolute_initial_gradient_min=min_step)

if __name__=='__main__':
    print(json.dumps(audit(),sort_keys=True,indent=2,allow_nan=False))
