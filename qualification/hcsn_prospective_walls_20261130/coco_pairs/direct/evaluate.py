"""Evaluate all sealed heads on the original and additional never-trained 512-image pools."""
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;sys.path.insert(0,str(ROOT))
from heads import DirectPair,apply_head,front
from fit_only import acquire_model,SEEDS
from fit import scores
from binding import digest

def evaluate():
    torch.set_num_threads(1);work=ROOT/'working';dest=work/'direct_heads'
    seal=json.loads((HERE/'head_seal.json').read_text());source=json.loads((HERE/'external_source.json').read_text())
    assert all(digest(HERE/k)==v for k,v in seal['code'].items())
    assert source['prepared_sha']==digest(work/'external_512.npz')
    assert seal['weights_bank_sha256']==digest(ROOT/'checkpoints.pt')
    expected={'raw'}|{f'{arm}-{origin}-{seed}' for arm in ('price','transformer') for origin in ('bp','random') for seed in SEEDS}
    assert set(seal['rows'])==expected
    for k,row in seal['rows'].items():
        assert row['header_sha256']==digest(dest/(k+'.npz'))
    assert seal['rows']['raw']['deployed_sha256']==digest(dest/'raw.pt')
    report=dict(source=source,panels={})
    for panel,filename,lo in [('original',work/'cohort.npz',2304),('new',work/'external_512.npz',0)]:
        data=np.load(filename);owners=data['owners'];mask=owners>=lo
        img=torch.from_numpy(data['images'][lo:]);text=torch.tensor(data['captions'][mask].astype(np.int64));owners=owners[mask]-lo
        assert len(img)==512 and set(owners)==set(range(512));result={};per={}
        def record(key,ib,tb):
            rr=scores(ib,tb,owners);per[key]=rr.pop('per_image');result[key]={k:np.asarray(v).tolist() for k,v in rr.items()}
        raw=DirectPair(dict(np.load(dest/'raw.npz')));raw.load_state_dict(torch.load(dest/'raw.pt',weights_only=True))
        tic=time.perf_counter()
        with torch.no_grad():
            ia=raw.img(img).numpy();tb=raw.txt(text).numpy();record('raw',ia,tb)
        raw_seconds=time.perf_counter()-tic
        for seed in SEEDS:
            for arm in ('price','transformer'):
                for origin in ('bp','random'):
                    k=f'{arm}-{origin}-{seed}';model=acquire_model(arm,seed,origin);w=np.load(dest/(k+'.npz'))
                    a=front(model.img,img);b=front(model.txt,text)
                    record(k,apply_head(a,w['wi'],w['bi']),apply_head(b,w['wt'],w['bt']))
                    with torch.no_grad():
                        ai=torch.nn.functional.normalize(model.img.readout(torch.as_tensor(a)),dim=-1).numpy()
                        bi=torch.nn.functional.normalize(model.txt.readout(torch.as_tensor(b)),dim=-1).numpy()
                    record('native-'+k,ai,bi)
        rng=np.random.default_rng(8253);indices=rng.integers(512,size=(2500,512));contrasts={}
        for label,right in [('raw_minus_price_bp','native-price-bp'),('raw_minus_transformer_bp','native-transformer-bp'),('raw_minus_random_price_direct','price-random'),('raw_minus_trained_price_direct','price-bp'),('raw_minus_trained_transformer_direct','transformer-bp')]:
            paired=per['raw']-np.mean([per[f'{right}-{s}'] for s in SEEDS],axis=0)
            contrasts[label]=dict(mean=paired.mean(0).tolist(),fixed_gallery_image_bootstrap_95=np.quantile(paired[indices].mean(1),[.025,.975],axis=0).T.tolist())
        report['panels'][panel]=dict(rows=result,contrasts=contrasts,raw_inference_and_all_scores_seconds=raw_seconds)
        np.savez_compressed(HERE/(panel+'_per_image.npz'),**per)
    prior=json.loads((ROOT/'results.json').read_text());old=report['panels']['original']['rows']
    delta=max(abs(np.asarray(prior['cca']['held']['mean'])-old['raw']['mean']))
    for arm in ('price','transformer'):
        for s in SEEDS:
            delta=max(delta,max(abs(np.array(prior['rows'][f'{arm}-{s}']['mean'])-old[f'native-{arm}-bp-{s}']['mean'])))
    assert delta<1e-12,delta
    report['max_original_rank_score_replay_error']=delta
    (HERE/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':evaluate()
