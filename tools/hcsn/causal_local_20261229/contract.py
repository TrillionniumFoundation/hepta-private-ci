"""Prefix-only disjoint controller. Names refer to the pinned authored lexicon."""
import itertools
import numpy as np
from lexicon import ID, WEIGHT

HINTS = (('assertion','quality','qa_phrase'),
         ('reference','pedagogy','publishing','example_phrase'),
         ('capability','want','proposal_phrase'))
ROUTES = {ID[name]:i for i,group in enumerate(HINTS) for name in group}
STOP = {ID[k] for k in ('negative','fault_phrase','repair')}
FOCUS = ID['failure']
TARGETS = np.eye(4,dtype=float)[[3,2,1]]
MIX = np.array([.2,0.,.1,.7])


def slots(sequences):
    route = np.full((len(sequences),max(map(len,sequences))),-1,dtype=np.int16)
    for i,seq in enumerate(sequences):
        current, blocked = -1,False
        for k,v in enumerate(seq):
            if v in STOP:
                blocked = True
            if v in ROUTES:
                current = ROUTES[v]
            if v==FOCUS and not blocked:
                route[i,k]=current
    return route


def cases():
    prompts = [[i] for i in range(32)]
    anchors = [[ID[category[0]], FOCUS] for category in HINTS]
    inputs = [list(pair)+[FOCUS] for pair in itertools.product(range(32),repeat=2)]
    for u in HINTS:
        for v in HINTS:
            for old, new in itertools.product(u,v):
                inputs.extend([[ID[old],FOCUS,ID[new],FOCUS],
                               [ID[old],ID['negative'],FOCUS,ID[new]],
                               [ID[old],FOCUS,ID[new],ID['interface']]])
    return prompts+anchors+inputs


def pred_events():
    rng=np.random.default_rng(29943)
    x=rng.uniform(-1,1,(64,8,32)).astype(np.float32)
    x[:,:,4:8]=np.abs(x[:,:,4:8])
    x[:,:,12:16]=np.abs(x[:,:,12:16])
    x[:,:,16:20]=rng.integers(0,2,(64,8,4))
    x[:,:,24:]=np.abs(x[:,:,24:])
    x[-2:]=x[-2]
    x[-2:,-1,[0,4,8,16]]=[-.5,.5,-.5,1.]
    x[-1,-1,4]=np.nextafter(np.float32(.5),np.float32(0.))
    eligible=(x[:,:,0]<0)&(x[:,:,4]>=.5)&(x[:,:,8]<=0)&(x[:,:,16]==1)
    return x,eligible.astype(np.int16)-1
