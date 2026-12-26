"""Check whether the unpaired E64 galleries actually support common-event coupling."""
import json
from pathlib import Path
import time
import numpy as np
from action_fit import configure,inputs,write,digest
from action_metrics import require
from successor_fit import Batch
from successor_metrics import ordering
from coupling import run


def measure(features,events,mean=None,settings=None):
    train=mean is None
    xs=inputs(features,events,train)
    _,pan,ref=xs
    if train:
        mean=ref.mean(0)
    e=json.loads(events.read_bytes())
    ids=ordering(e[8:] if train else e[:8])
    src,_=ids
    b=Batch(xs,ids,mean)
    valid=b.m.numpy()
    # Calendar and owner IDs do not enter the feature scores. For each admissible
    # image, read the matched record only in the privileged arm and for reporting.
    paired=np.stack([pan.targets[pan.lookup[1,m[1]]] for m in valid])
    keys=b.k.double().numpy()
    x=(b.x-mean).double().numpy()
    x/=np.linalg.norm(x,axis=-1,keepdims=True)
    require(b.people==7 and len(src)==(29 if train else 28),'partition')
    started=time.perf_counter()
    answers={}
    for kind in ('inferred','known'):
        setting=None if train else settings[kind]['setting']
        answers[kind]=run(keys,valid,x,b.y.numpy(),b.w.numpy(),paired,kind=='known',setting)
    return mean,dict(n=len(src),people=b.people,results=answers,seconds=time.perf_counter()-started)


def study(features,events,frozen,report):
    configure()
    mean,fit=measure(features,events)
    write(frozen,fit)
    settings=json.loads(frozen.read_bytes())['results']
    _,out=measure(features,events,mean,settings)
    write(report,dict(**out,frozen=digest(frozen)))


if __name__=='__main__':
    import sys
    study(*(Path(x) for x in sys.argv[1:]))
