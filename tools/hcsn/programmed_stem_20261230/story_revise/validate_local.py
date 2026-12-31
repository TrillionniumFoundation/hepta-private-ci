"""Analytic real-amplitude perturbation envelope with separately measured float mismatch."""
from pathlib import Path
from fractions import Fraction
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from feedback import D,MODES,learn,score_file,decode
from write import bank
def validate(old,new,parent,child):
    p=decode(parent)
    assert np.array_equal(p,old)
    assert np.array_equal(decode(child),new)
    target=2*(np.eye(5)[new]-np.eye(5)[old])
    delta=(child[:,:,:5].astype(float)-parent[:,:,:5])-target
    leak=np.zeros_like(delta)
    scale=np.zeros_like(delta)
    n=0
    for i,j in zip(*np.nonzero(new!=old),strict=True):
        d=np.array([float(bank.G[int(h)]/bank.G[0]) if h else 0. for h in bank.HAM[j]])
        item=d[:,None]*target[i,j]
        leak[i]+=item
        scale[i]+=np.abs(item)
        n+=1
    # In exact real algebra A expels the common-source component.
    # Rounding of applying edits, input activations and BLAS reductions is measured.
    error=float(abs(delta-leak).max())
    bound=float(scale.max())
    base_margin=float(np.min(abs(parent[:,:,:5])))
    shifted=parent[:,:,:5].astype(float)+target
    sign=2*np.eye(5)[new]-1
    minimum_shift=float(np.min(shifted*sign))
    empirical=minimum_shift-bound-error
    realized=float(np.min(child[:,:,:5]*sign))
    assert realized+1e-12>=empirical
    return dict(changes=n,ratio=str(bank.G[1]/bank.G[0]),
       max_interference=float(abs(leak).max()),absolute_sum_bound=bound,observed_discrepancy=error,
       base_margin=base_margin,exact_target_shift=minimum_shift,posthoc_floor=empirical,
       observed_margin=realized)
def main(raw,s,stage):
    versions,_=learn(raw,s)
    for path in [stage/'two.f32',stage/'dense.f32']:
        assert np.array_equal(decode(score_file(path)),versions['two'])
    r={k:validate(versions['parent'],versions[k],score_file(s),score_file(stage/('dense.f32' if k=='two' else k+'.f32'))) for k in MODES}
    print(json.dumps(r,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
