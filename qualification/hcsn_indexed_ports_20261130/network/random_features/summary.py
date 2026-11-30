"""Summarize independently selected random-feature families using a paired cluster bootstrap over held videos."""
import json
from pathlib import Path
import sys
import numpy as np

def summarize(out,mosi):
    dirs=[38071,38113,38287];panels=[np.load(out/f'{s}.predictions.npz') for s in dirs]
    rep=[json.loads((out/f'{s}.test.json').read_bytes()) for s in dirs]
    ridge=np.load(mosi/'ridge_predictions.npz')
    neural=np.load(mosi/'test_predictions.npz');y=panels[0]['y'];vid=panels[0]['videos']
    assert all(np.array_equal(p['videos'],vid) and np.array_equal(p['y'],y) for p in panels)
    assert np.array_equal(neural['videos'],vid) and np.array_equal(neural['y'],y)
    err={k:np.mean([abs(p[k]-y) for p in panels],0) for k in ['finance','brownian','tanh']}
    for k in ['all','text']:err['ridge_'+k]=abs(ridge[k]-y)
    for k in ['finance','brownian','lif','attention']:
        err['sequence_'+k]=np.mean([abs(neural[f'{k}-{s}_all']-y) for s in dirs],0)
    names,g=np.unique(vid,return_inverse=True);n=np.bincount(g)
    picks=np.random.default_rng(81306).integers(0,len(n),size=(10000,len(n)))
    result={}
    for k,e in err.items():
        sums=np.bincount(g,weights=err['finance']-e);draw=sums[picks].sum(1)/n[picks].sum(1)
        result[k]=dict(MAE=e.mean(),finance_minus_candidate=(err['finance']-e).mean(),
                       cluster_interval=np.quantile(draw,[.025,.975]).tolist())
    inter={k:[row['families'][k]['wide_interpolation'] for row in rep] for k in ['finance','brownian','tanh']}
    return dict(segments=len(y),videos=len(names),seeds=dirs,matched=result,wide_interpolation=inter)

if __name__=='__main__':
    out,mosi=map(Path,sys.argv[1:]);(out/'summary.json').write_text(json.dumps(summarize(out,mosi),indent=2)+'\n')