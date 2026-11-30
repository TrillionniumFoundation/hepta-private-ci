"""Pair masked-modality and frozen-probe results across identical held videos and utterances."""
import json
from pathlib import Path
import sys
import numpy as np

def run(out):
    kinds=('native','brownian','lif','attention');seeds=(38071,38113,38287)
    allp={};result={};probe={};mask={};base=None
    for kind in kinds:
        rows=[np.load(out/f'{kind}-{s}.held.npz') for s in seeds];allp[kind]=rows
        y=rows[0]['y']
        if base is None:base=rows[0]
        assert all(np.array_equal(z['keys'],base['keys']) and np.array_equal(z['y'],base['y']) for z in rows)
        d=[json.loads((out/f'{kind}-{s}.dev.json').read_bytes()) for s in seeds]
        norm=np.array(d[0]['norm']);mask[kind]=np.mean([p['masked_errors'][:,:3] for p in rows],axis=0)
        frames=rows[0]['masked_errors'][:,3]
        for a in ['pretrained','random']:
            probe[kind+'_'+a]=np.mean([abs(z[a]-y) for z in rows],axis=0)
        result[kind]=dict(params=d[0]['parameters'],learn_s=np.mean([r['optimizer_s'] for r in d]),
            chosen=[r['selected_step'] for r in d],masked_metrics=(mask[kind].sum(0)/frames.sum()).tolist(),
            mean_normalized_pretrain_error=float(np.mean(mask[kind].sum(0)/frames.sum()/norm)),
            frozen_probe_MAE=float(probe[kind+'_pretrained'].mean()),random_probe_MAE=float(probe[kind+'_random'].mean()))
    mask['constant']=base['constant_errors'][:,:3]
    result['constant']=dict(masked_metrics=(mask['constant'].sum(0)/frames.sum()).tolist())
    video,grp=np.unique(base['videos'],return_inverse=True);ids=np.random.default_rng(81306).integers(0,len(video),size=(10000,len(video)))
    def paired(diff,size):
        sums=np.bincount(grp,weights=diff);cnt=np.bincount(grp,weights=size);sam=sums[ids].sum(1)/cnt[ids].sum(1)
        return dict(effect=float(diff.sum()/size.sum()),CI95=np.quantile(sam,[.025,.975]).tolist())
    compare={}
    for k,v in mask.items():compare['native_masked_minus_'+k]=[paired(mask['native'][:,j]-v[:,j],frames) for j in range(3)]
    for k,v in probe.items():compare['native_pretrained_minus_'+k]=paired(probe['native_pretrained']-v,np.ones(len(y)))
    for k in kinds:compare[k+'_pretrained_minus_own_random']=paired(probe[k+'_pretrained']-probe[k+'_random'],np.ones(len(y)))
    return dict(held_videos=len(video),utterances=len(y),tokens=int(frames.sum()),arms=result,paired=compare)

if __name__=='__main__':
    out=Path(sys.argv[1]);(out/'summary.json').write_text(json.dumps(run(out),indent=2)+'\n')
