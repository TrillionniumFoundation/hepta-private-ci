"""Cross-check full batches against both downloaded archives, using only NumPy."""
import argparse
import json
from pathlib import Path
import numpy as np
if __package__:
    from .hcsn import Model,HEADS,PINS,MODES,proposals,require
else:
    from hcsn import Model,HEADS,PINS,MODES,proposals,require


def check(models,edits,weights,size,mode):
    model = Model(models,edits,size,mode)
    source = weights/'corrected'/size/'predictions.npz'
    control = source
    if mode!='base':
        control = edits/'event_replay'/size/('local.npz' if mode=='first' else 'full.npz')
    with np.load(source,allow_pickle=False) as direct:
        x = direct['x']
    with np.load(control,allow_pickle=False) as other:
        ref = {k:other[k] for k in HEADS}
    require(x.shape==(14,128,32),'unexpected replay shape')
    _,heads,_ = model.forward(x)
    n = int(np.sum(proposals(ref,x[...,12:16])!=proposals(heads,x[...,12:16])))
    errors = {k:float(np.max(abs(heads[k]-ref[k]))) for k in HEADS}
    require(n==0 and all(v<2.e-5 for v in errors.values()),'head or proposal mismatch')
    return dict(**model.receipt(),positions=14*128,errors=errors,proposal_flips=n)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('edits',type=Path)
    p.add_argument('weights',type=Path)
    p.add_argument('sizes',nargs='+',choices=PINS)
    p.add_argument('--mode',choices=MODES)
    a = p.parse_args()
    for size in a.sizes:
        for mode in ((a.mode,) if a.mode else MODES):
            print(json.dumps(check(a.models,a.edits,a.weights,size,mode),allow_nan=False),flush=True)
