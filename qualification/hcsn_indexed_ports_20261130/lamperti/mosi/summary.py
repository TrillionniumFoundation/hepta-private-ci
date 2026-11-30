"""Report official held metrics with video-cluster paired confidence intervals."""
import json
from pathlib import Path
import sys
import numpy as np

root=Path(sys.argv[1])
nn=json.loads((root/'test.json').read_text())
ridge=json.loads((root/'ridge.test.json').read_text())
d=np.load(root/'test_predictions.npz');base=np.load(root/'ridge_predictions.npz')
dev=[json.loads(p.read_text()) for p in root.glob('*-*.dev.json')]
y=d['y'];videos,groups=np.unique(d['videos'],return_inverse=True)
seeds=[38071,38113,38287]
summary={};errors={}
for k,rows in nn.items():
    modes={}
    for mode in ('all','no_text','no_av'):
        modes[mode]={m:float(np.mean([v[mode][m] for v in rows])) for m in ('mae','pearson','nonneutral_accuracy')}
    selected=[v for v in dev if v['kind']==k]
    summary[k]=dict(modes=modes,time_s=float(np.mean([v['optimizer_s'] for v in selected])),params=selected[0]['arm_trainable'])
    errors[k]=np.mean([abs(y-d[f'{k}-{s}_all']) for s in seeds],axis=0)
for k,vals in ridge.items():
    summary['ridge_'+k]=vals['scores'][0]
    errors['ridge_'+k]=abs(base[k]-y)
counts=np.bincount(groups);rng=np.random.default_rng(81306);idx=rng.integers(0,len(videos),size=(10000,len(videos)))
diff={}
for k,loss in errors.items():
    delta=errors['finance']-loss
    sums=np.bincount(groups,weights=delta)
    draw=sums[idx].sum(1)/counts[idx].sum(1)
    diff[k]={'finance_minus_candidate_MAE':float(delta.mean()),'video_paired_95':np.quantile(draw,[.025,.975]).tolist()}
out=dict(utterances=len(y),videos=len(videos),nonneutral=int(np.count_nonzero(y)),summary=summary,contrasts=diff)
(root/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
