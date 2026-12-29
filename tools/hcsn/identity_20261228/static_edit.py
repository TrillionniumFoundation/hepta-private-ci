"""Materialize the frozen static ablation in the first F32 drive and replay without labels."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import numpy as np

from ..standalone_20261228.hcsn import (Model,VALUES,dct_modes,hash_array,encode,proposals,HEADS)
from .identity import N,require,evidence
from .predict import inputs,physical,decision,clock

DRIVE = np.array([-1.,-.5,0.,.25,.5,.75,1.],dtype='<f4')*np.float32(.4)
BLOCK = 'blocks.0.drive.weight'


def factors(w,width):
    ids = np.searchsorted(VALUES,w)
    require(np.array_equal(VALUES[ids],w),'unsupported field')
    basis = dct_modes(width,np.arange(40,40+len(w)))
    return (DRIVE[ids].T.astype(float)@basis/math.sqrt(.75*width)).astype('<f4')


def install(models,edits,size,words,writes):
    """Rebuild against the base. Never mutate stored parameters or an old edit."""
    m = Model(models,edits,size,'first')
    actual,meta = physical(m,words,writes)
    d = m.width
    new = np.where(meta[1],np.float32(0),actual)
    require(np.array_equal(factors(actual,d),m.factors),'old factor reconstruction')
    old = m.tensor(BLOCK)
    m.factors = factors(new,d)
    parent = Model(models,edits,size,'base').tensor(BLOCK)
    idx = np.arange(d)
    edited = parent+m.factors[(idx//2)%4]*(1-2*(idx%2)).astype('<f4')[:,None]
    entry = dict(block=BLOCK,pre=hash_array(parent),post=hash_array(edited),
                 changed=int(np.count_nonzero(parent!=edited)))
    m.edited = {BLOCK:entry}
    m.lexicon_digest = hash_array(new)
    description = dict(intervention='identity.static.v1',width=d,size=size,
                       source_drive=m.identity['drive'],parent=m.identity['parent'],
                       factors_sha256=hash_array(m.factors),lexicon_sha256=m.lexicon_digest,
                       scalar_edits=int(np.count_nonzero(new!=actual)),factor_scalars=m.factors.size,
                       previous_matrix=hash_array(old),changed_vs_previous=int(np.sum(edited!=old)),
                       **entry)
    m.identity['drive'] = sha256(json.dumps(description,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    _,probe = m.decode(np.arange(N+32))
    require(np.array_equal(probe[:N],new) and not np.any(probe[N:]),'changed drive decode')
    return m,probe[:N],description


def run(size,patterns,models,edits,runs,bundle=None):
    events,words,writes = inputs(patterns,edits)
    model,weights,update = install(models,edits,size,words,writes)
    raw = np.stack([evidence(seq,weights) for seq in events])
    unique,inv = np.unique(np.clip(raw,-1,1),axis=0,return_inverse=True)
    x = encode(np.concatenate((unique,unique!=0,np.zeros_like(unique),np.ones_like(unique)),axis=2))
    h,_,_ = model.forward(x)
    basis = dct_modes(model.width,range(32,40))
    readout = ((.36*basis[:4]+.64*basis[4:])*(8/math.sqrt(model.width))).astype('<f4')
    pred = decision(h[:,-1]@readout.T)
    with np.load(runs/(size+'.npz'),allow_pickle=False) as controls:
        expected = controls['static40']
    require(len(expected)==len(raw),'control size')
    out = dict(**model.receipt(),modification=update,addresses=N,empty_addresses=32,
               patterns=len(events),unique_signals=len(unique),positions=4*len(unique),
               compact_mismatches=int(np.sum(pred!=decision(clock(unique)))),
               pattern_mismatches=int(np.sum(pred[inv.reshape(-1)]!=expected)))
    if bundle:
        with np.load(bundle/'corrected'/size/'predictions.npz',allow_pickle=False) as origin:
            x = origin['x']
        with np.load(edits/'event_replay'/size/'local.npz',allow_pickle=False) as ref:
            require(x.shape==(14,128,32) and x.dtype==np.float32,'event replay')
            _,heads,_ = model.forward(x)
            prior = {k:ref[k] for k in HEADS}
            peaks = {k:float(np.max(abs(heads[k]-prior[k]))) for k in HEADS}
            mask = x[...,12:16]
            changed = proposals(prior,mask)!=proposals(heads,mask)
            out['event_control'] = dict(sequences=len(x),events=int(changed.size),
                                        proposal_changes=int(changed.sum()),peak_delta=peaks)
    return out


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('patterns','models','edits','runs'):
        p.add_argument(n,type=Path)
    p.add_argument('sizes',nargs='+',choices=('0.1B','0.5B','1B'))
    p.add_argument('--bundle',type=Path)
    a = p.parse_args()
    for size in a.sizes:
        print(json.dumps(run(size,a.patterns,a.models,a.edits,a.runs,a.bundle),
                         sort_keys=True,allow_nan=False),flush=True)
