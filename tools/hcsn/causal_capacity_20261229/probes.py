"""Deterministic valid finite differences, no labels or random numbers."""
from pathlib import Path
import hashlib
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
STEM=HERE.parent/'causal_stem_20261229'
sys.path.insert(0,str(STEM))
from stem import check, digest, Q
from infer import verified_model
from native import Native

CHANNELS=tuple(range(16))+tuple(range(20,32))
AXES=tuple((t,j) for t in range(3) for j in CHANNELS)
SIZES=('compact','0.1B','0.5B','1B')
LADDER=(64,128,896,960,1920,2016,2352)
TOL=2e-5
ANCHORS=85
N=2352
active=tuple(((t,4+i),(2,24+i)) for t in range(2) for i in range(4))
# Rotating each offset across channels and lags avoids a fixed first frame.
pairs=active+tuple(((s,CHANNELS[j]),(t,CHANNELS[(j+offset)%28]))
    for offset in range(28) for j in range(28) for s,t in ((0,1),(1,2),(0,2))
    if ((s,CHANNELS[j]),(t,CHANNELS[(j+offset)%28])) not in active)


def target(x):
    c=x[:,:2,4:8].astype('d')-.5
    return (c[:,0]/2+c[:,1])*x[:,2,24:28]/8


def make():
    rows=[]
    group={}
    def append(axes=(),scale=1.,negative=False):
        x=np.zeros((3,32),'f')
        x[:,4:8]=.5
        x[:,16:20]=1
        for i,j in axes:
            if 4<=j<8:
                x[i,j]+=(.5 if not negative else -.5)*scale
            else:
                x[i,j]=scale
        rows.append(x)
    append()
    for a in AXES:
        append([a])
    for edge in pairs:
        append(edge)
    check(len(rows)==ANCHORS+N,'row count')
    start=len(rows)
    for edge in active:
        append(edge,.5)
    group['half']=(start,len(rows))
    start=len(rows)
    for edge in active:
        append(edge,negative=True)
    group['negative']=(start,len(rows))
    start=len(rows)
    for mask in range(16):
        for distractors in (False,True):
            axes=[(i%2,4+i) for i in range(4)]
            axes+=[(2,24+i) for i in range(4) if mask>>i&1]
            if distractors:
                axes+=[(0,20),(1,13),(2,10)]
            append(axes)
    group['composition']=(start,len(rows))
    x=np.stack(rows)
    check(np.all(abs(x)<=1) and np.all((x[:,:,4:8]>0)|(x[:,:,:4]==0)),'valid inputs')
    check(len(set(z.tobytes() for z in x))==len(x),'duplicate probes')
    y=target(x)
    check(np.count_nonzero(y[:ANCHORS+N])==8 and
          np.count_nonzero(y[ANCHORS:ANCHORS+8])==8,'gain table')
    return x,y,group


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify():
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,p=line.split('  ',1)
        check(h==sha(HERE/p),'source '+p)
