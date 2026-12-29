"""Deterministic fixtures. Public binary events or existing synthetic data only."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'causal_stem_20261229'
MEM=HERE.parent/'causal_mem_20261229'
sys.path[:0]=[str(BASE),str(MEM)]
from shadow import events,canonical
from stem import check,digest,Q
from slot import Kernel
from native import Native
from shadow import Readout
from infer import verified_model
from protected import edit


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(data):
    return sha(canonical(data))


def sources(name):
    if name=='public':
        rows=json.loads((BASE/'panel.json').read_bytes())
        item=next(x for x in rows if len(x['events'])>=13 and len({e[2] for e in x['events']})==2)
        label=[item['repo'],item['workflow']]
        material=[]
        for t,k,y in item['events'][:13]:
            x=np.zeros(32,'f')
            x[0]=2*y-1
            material.append((str(k),x))
    elif name=='synthetic':
        e=events()[0]
        material=[(str(i+1),e[i%len(e)].copy()) for i in range(13)]
        label=['synthetic','four-events-v1']
    else:
        raise ValueError('unknown stream')
    rows=[dict(seq=i, source='R' if i in (5,8) else 'kept', record=k, stream=label,
               x=x.tolist()) for i,(k,x) in enumerate(material,1)]
    return rows[:12],rows[12]


def recipe(head,key,scores,seq):
    """Update a real PRED row for use after this event. No change of the body."""
    check(seq in (4,5,9),'edit point')
    # A scale-limited authored numeric adjustment. Both the hidden key and
    # target depend on this event's history, including previous edits.
    previous=head[8:9].copy()
    sign=1 if seq in (4,9) else -1
    target=float(scores['PRED'][0])/Q + sign/32 + float(scores['MEM'][0])/(64*Q)
    candidate,stats=edit(previous,key,np.array([[target]]),np.empty((0,key.shape[1])),
                         max_norm=.125)
    result=head.copy()
    result[8]=candidate[0]
    return result,dict(target=target,stored_norm=stats['stored_norm'],
                       changed=stats['changed_coefficients'])
