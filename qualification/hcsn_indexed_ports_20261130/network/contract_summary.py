"""Paired comparisons over official CMU-MOSI videos for held price-contract variants."""
import argparse
import json
from pathlib import Path
import numpy as np

def summarize(source,variant):
    data=np.load(variant/'test_predictions.npz')
    base=np.load(source/'test_predictions.npz')
    if not np.array_equal(data['keys'],base['keys']):raise ValueError('held segment keys differ')
    y=data['y'];seeds=[38071,38113,38287]
    profiles={'new_contract':np.mean([abs(data[f'{s}_all']-y) for s in seeds],axis=0)}
    for k in ['finance','brownian','lif','attention']:
        profiles[k]=np.mean([abs(base[f'{k}-{s}_all']-y) for s in seeds],axis=0)
    vs,g=np.unique(data['videos'],return_inverse=True);rng=np.random.default_rng(81306)
    ix=rng.integers(0,len(vs),size=(10000,len(vs)));n=np.bincount(g);res={}
    for k,v in profiles.items():
        d=profiles['new_contract']-v;w=np.bincount(g,weights=d)
        ci=np.quantile(w[ix].sum(1)/n[ix].sum(1),[.025,.975])
        res[k]=dict(MAE=float(v.mean()),new_minus_comparator=float(d.mean()),interval_video95=ci.tolist())
    return dict(official_segments=len(y),official_videos=len(vs),seeds=seeds,comparisons=res)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('variant',type=Path)
    a=p.parse_args();(a.variant/'summary.json').write_text(json.dumps(summarize(a.source,a.variant),indent=2)+'\n')