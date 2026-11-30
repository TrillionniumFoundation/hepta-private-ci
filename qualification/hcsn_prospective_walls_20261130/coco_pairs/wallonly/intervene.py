"""Third-gallery fixed-weight lower/upper/both put-feedback interventions."""
import json
import numpy as np
import torch
from net import ROOT,WallPair
from seal import HERE,WORK,SEEDS,read,sha
from evaluate import metrics,independent_scores


@torch.inference_mode()
def main():
    seal=read(HERE/'training-seal.json');primary=read(HERE/'results.json')
    assert primary['training_seal_sha']==sha(HERE/'training-seal.json')
    data=np.load(WORK/'third_512.npz')
    assert sha(WORK/'third_512.npz')==primary['third_sha']
    img=torch.from_numpy(data['images']);cap=torch.from_numpy(data['captions'].astype(np.int64));own=data['owners']
    out={};per={}
    for seed in SEEDS:
        name=f'full-{seed}';f=WORK/name/'selected.pt';assert sha(f)==seal['selections'][name]['selected_sha']
        m=WallPair('full',2048,read(ROOT/'quotes.json')).eval()
        m.load_state_dict(torch.load(f,weights_only=True))
        for ablate in ('none','lower','upper','both'):
            for tower in (m.img,m.txt):
                tower.first.mode='no_put' if ablate in ('lower','both') else 'full'
                tower.second.mode='no_put' if ablate in ('upper','both') else 'full'
            im,tx=metrics(m,img,cap)
            r,v=independent_scores(im,tx,own)
            if ablate=='none':
                ia=im;ta=tx
                assert np.max(np.abs(np.array(primary['rows']['third'][name]['mean'])-r['mean']))<1e-12
            def drift(x,y):
                dist=np.linalg.norm(x-y,axis=1)
                return {'mean':float(dist.mean()),'max':float(dist.max()),'q95':float(np.quantile(dist,.95))}
            key=f'{ablate}-{seed}';per[key]=v
            out[key]=dict(metrics={k:w.tolist() for k,w in r.items()},image_unit_l2_drift=drift(im,ia),caption_unit_l2_drift=drift(tx,ta))
    intervals={};ids=np.random.default_rng(44091).integers(512,size=(5000,512))
    for k in ('lower','upper','both'):
        delta=np.mean([per[f'none-{s}']-per[f'{k}-{s}'] for s in SEEDS],axis=0)
        intervals[k]={'full_minus_cut':delta.mean(0).tolist(),'ci':np.quantile(delta[ids].mean(1),[.025,.975],axis=0).T.tolist()}
    np.savez_compressed(HERE/'intervention-per-image.npz',**per)
    (HERE/'intervention.json').write_text(json.dumps(dict(rows=out,contrasts=intervals,primary_sha=sha(HERE/'results.json'),
           fixed_weights_only=True),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    torch.set_num_threads(1);main()
