"""Direct-write two protected ACT rows, then use the real 0.1B dense CPU recurrence."""
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import sys

import numpy as np
from desktop_expand import BASE,HEADS

sys.path.insert(1,str(BASE.parents[2]))
from tools.hcsn.grounded_stem_20261230 import physical_actions as core
from tools.hcsn.grounded_stem_20261230.scale_cold import load_manifest
from tools.hcsn.grounded_stem_20261230.scale_visit_dense import dense_history
from tools.hcsn.grounded_stem_20261230.scale_replay import require

SCALE='0.1B'
PARENT='e9f36dae92ae1eee229e0b84f73c7b18c2114ef0076b1097ed5241764f7884d6'
D=len(HEADS[0])
NHEADS=len(HEADS)


def make(folder):
    program=core.r.program_for(SCALE)
    manifest=json.loads((BASE/'scale_results.json').read_bytes())['scales'][SCALE]
    require(manifest['ordered_f32_sha256']==PARENT,'parent pin')
    parent,_=load_manifest(Path(folder)/SCALE,manifest,program)
    cfg=program.config
    w,slots=core.write(parent,cfg)
    original=core.digest(w,program)
    drive=w['blocks.0.drive.weight']
    projection=w['input_projection.weight'].astype(np.float64)
    require(cfg.layers==24 and cfg.width==1024 and D<25,'unexpected width')
    require(not np.any(w['heads.ACT.bias'][:NHEADS]),'ACT bias')
    # M^T M = (width/64) I before F32 rounding. Write the two coefficient
    # vectors through the adjoint of the projection into independent protected slots.
    for i,coefficients in enumerate(HEADS):
        row=np.zeros(32)
        row[:D]=np.array(coefficients)*5.
        beta=(64./cfg.width)*math.sqrt(1./64+cfg.rms_eps)*core.GAIN
        drive[i]=((row@projection.T)*beta).astype('<f4')
        w['heads.ACT.weight'][i]=slots[i]
    info=dict(parent=PARENT,template=original,child=core.digest(w,program),parameters=manifest['parameters'],
              scales=SCALE,layers=cfg.layers,width=cfg.width,arrays=len(parent),head_weights=HEADS,
              drive_rows=sha256(drive[:NHEADS].tobytes()).hexdigest(),
              act_rows=sha256(w['heads.ACT.weight'][:NHEADS].tobytes()).hexdigest(),
              modified_from_parent=sum(int(np.count_nonzero(x!=parent[k])) for k,x in w.items()
                                       if x is not parent[k]))
    return w,cfg,info


def encode(bits):
    arr=np.asarray(bits)
    require(arr.ndim==2 and arr.shape[1]==D and arr.dtype.kind in ('i','u')
            and np.logical_or(arr==0,arr==1).all(),'binary input')
    x=np.zeros((len(arr),32),dtype=np.float64)
    x[:,:D]=arr/5.
    x[:,-1]=np.sqrt(1-np.sum(x*x,axis=1))
    return x.astype('<f4')


def forward(w,cfg,bits,block=128):
    events=encode(bits)
    raw=np.empty((len(bits),NHEADS),dtype='<f4')
    for begin in range(0,len(bits),block):
        chunk=events[begin:begin+block]
        hidden=dense_history(w,cfg,chunk[:,None])[:,0]
        raw[begin:begin+len(chunk)]=hidden@w['heads.ACT.weight'][:NHEADS].T+w['heads.ACT.bias'][:NHEADS]
    scores,errors=core.decode(raw)
    exact=np.asarray(bits,dtype=np.int64)@np.asarray(HEADS,dtype=np.int64).T
    require(np.array_equal(scores,exact),'physical counterexample; no integer fallback')
    return scores.tolist(),dict(events=len(bits),decoded=scores.size,mismatches=0,
                                maximum_error=float(np.max(errors)),limit=float(.45*core.SEP),
                                input_sha256=sha256(events.tobytes()).hexdigest(),
                                output_sha256=sha256(raw.tobytes()).hexdigest())


def verify_cube(w,cfg):
    bits=list(itertools.product((0,1),repeat=D))
    _,info=forward(w,cfg,bits)
    return info
