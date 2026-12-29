"""Standalone CPU research reader. No writes to any live host."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import numpy as np
from stem import Stem, SIZES, HEADS, check, digest
from program import pick

ROOT = Path(__file__).resolve().parent


def verified_model(size, variant='base'):
    path = ROOT/'results'/size
    ledger = json.loads((path/'build.json').read_bytes())
    weights = path/'weights.npz'
    check(hashlib.sha256(weights.read_bytes()).hexdigest()==ledger['blob_sha256'], 'weight identity')
    model = Stem.load(weights)
    check(model.preset==size and model.gain==.25,'profile')
    if variant=='ci':
        other = Stem.load(path/'ci_prior.npz')
        info = json.loads((path/'transfer.json').read_bytes())
        expected = model.head.copy()
        expected[8] *= np.float32(.75)
        expected[8,-1] += np.float32(.225)
        check(other.gain==.25 and other.preset==size and np.array_equal(other.book,model.book) and
              digest(other.head)==info['candidate'] and np.array_equal(other.head,expected),
              'PRED derivative')
        model=other
    else:
        check(variant=='base','variant')
    return model


def inputs(path):
    if path:
        x = np.asarray(json.loads(Path(path).read_bytes()))
        check(x.ndim==2 and x.shape[1]==32 and 1<=len(x)<=128 and
              x.dtype.kind in 'fiu' and np.all(np.abs(x.astype('d'))<=1), 'shape/domain')
    else:
        x = np.zeros((3,32))
        x[:,:4] = [[1,0,-1,0],[0,1,0,0],[1,1,-1,1]]
        x[:,4:8] = abs(x[:,:4])
        x[:,16:20] = [1,1,1,0]
        x[:,28:32] = 1
    check(np.isin(x[:,16:20],(0,1)).all() and (x[:,4:8]>=0).all() and
          (x[:,12:20]>=0).all() and (x[:,24:]>=0).all() and
          np.all((x[:,4:8]>0)|(x[:,:4]==0)), 'mask/confidence/cost/budget')
    return x[None].astype('f')


def infer(model,x,op):
    keys, state = model.run(x,native=op)
    y = model.predict(keys)[0]
    choice = pick(y[:,5],x[0,:,16:20].astype(bool))
    return dict(preset=model.preset,authority='DENY_ALL',executed_actions=0,
        backend='HIA v9 recurrence' if op else 'NumPy Q24 reference',
        raw_scores={name:y[:,i].tolist() for i,name in enumerate(HEADS)},
        proposals=choice.tolist(),abstain_index=4,state_sha256=digest(state))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('preset',choices=SIZES)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--variant',choices=['base','ci'],default='base')
    parser.add_argument('--hia',action='store_true')
    parser.add_argument('--export-f32',type=Path)
    args=parser.parse_args()
    model=verified_model(args.preset,args.variant)
    with tempfile.TemporaryDirectory() as tmp:
        if args.hia:
            from native import Native
            kernel=Native(tmp)
        else:
            kernel=None
        reply=infer(model,inputs(args.input),kernel)
    if args.export_f32:
        desc=model.materialize(args.export_f32)
        if args.variant=='base':
            check(desc==json.loads((ROOT/'results'/args.preset/'manifest.json').read_bytes()),'manifest')
        reply['expanded_sha256']=desc['sha256']
        reply['expanded_bytes']=desc['bytes']
    print(json.dumps(reply,indent=2,allow_nan=False))
