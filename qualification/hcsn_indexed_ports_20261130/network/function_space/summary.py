"""Patient-paired errors under different input and output grids for a frozen waveform operator."""
import json
from pathlib import Path
import sys
import numpy as np

def aggregate(root):
    seeds=[38071,38113,38287];f=[np.load(root/f'{s}.pred.npz') for s in seeds]
    subjects,groups=np.unique(f[0]['subject'],return_inverse=True)
    assert all(np.array_equal(z['subject'],f[0]['subject']) and np.array_equal(z['start'],f[0]['start']) for z in f)
    ids=np.random.default_rng(81306).integers(0,len(subjects),size=(10000,len(subjects)));counts=np.bincount(groups)
    def ci(d):
        sums=np.bincount(groups,weights=d);return np.quantile(sums[ids].sum(1)/counts[ids].sum(1),[.025,.975]).tolist()
    out={}
    for n in [32,64,128,256]:
        for m in [64,93,256]:
            key=f'{n}_{m}';losses={};corr={}
            for k in ['native','brownian','tanh','linear','mean']:
                losses[k]=np.mean([z[f'{k}_{key}_mse'] for z in f],axis=0)
                cv=np.array([z[f'{k}_{key}_cor'] for z in f])
                corr[k]=float(np.nanmean(cv)) if np.any(np.isfinite(cv)) else None
            out[key]={k:dict(MSE=float(v.mean()),native_minus_arm=float((losses['native']-v).mean()),
                        CI95=ci(losses['native']-v),window_correlation=corr[k]) for k,v in losses.items()}
    verified=[json.loads((root/f'{s}.test.json').read_bytes()) for s in seeds]
    nested=max(v for z in verified for k,v in z.items() if k.endswith('nested_error'))
    return dict(test_windows=len(groups),test_persons=len(subjects),grid_arms=out,maximum_nested_grid_inconsistency=nested)

if __name__=='__main__':
    d=Path(sys.argv[1]);v=aggregate(d);(d/'summary.json').write_text(json.dumps(v,indent=2)+'\n')