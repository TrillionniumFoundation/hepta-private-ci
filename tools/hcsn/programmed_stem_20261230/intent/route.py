"""Task-addressed readout from a sequence of words. Never executes a task."""
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from intent.weights import TASKS,drive,load
from stem import recurrent


def state_scores(events,model,arm='clock'):
    if arm not in ('clock','reset','no_theta','hia48','reverse','flat'):
        raise ValueError('unknown arm')
    x=np.asarray(events,float)
    if x.ndim!=2 or x.shape[1]!=7 or not 1<=len(x)<=512 or not np.isfinite(x).all() or x.min()<0 or x.max()>16:
        raise ValueError('expected 1..512 nonnegative rows with seven columns')
    x=x[::-1] if arm=='reverse' else x
    z=np.stack([x,-x])*model['scale']
    if arm=='reset':
        z=z.reshape(-1,1,7)
    seq,calls=recurrent(z,'hia48' if arm=='hia48' else 'f64',dt=model['dt'],use_theta=arm!='no_theta')
    yes,no=seq.reshape(2,len(x),-1,7)
    parts=yes-no
    weight=np.array(model['readout'][:parts.shape[1]])
    if arm=='flat':
        evidence=x/16
    else:
        evidence=((weight/weight.sum())[None,:,None]*parts).sum(1)
    decay=1+model['early']*np.exp(-np.arange(len(x))/4.)
    f=evidence*decay[:,None]
    return model['peak']*f.max(0)+model['total']*f.sum(0),calls


def select(scores):
    top=float(np.max(scores))
    candidates=np.flatnonzero(np.abs(scores-top)<1e-10)
    return int(candidates[0]) if len(candidates)==1 and top>1e-10 else -1


def route(text):
    model=load()
    x=drive(text,model)
    scores,calls=state_scores(x,model,'hia48')
    idx=select(scores)
    return dict(intent=TASKS[idx] if idx>=0 else None, scores=scores.tolist(),
                hia_theta_calls=calls,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    import json
    print(json.dumps(route(sys.argv[1]),sort_keys=True))
