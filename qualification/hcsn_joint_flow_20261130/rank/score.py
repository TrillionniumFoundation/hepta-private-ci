"""Replay sealed heads in the original image tower on three disjoint query panels."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

from fit_heads import HERE, PRIOR, SEEDS, BUDGETS, sha

@torch.inference_mode()
def main(root):
    torch.set_num_threads(1)
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs, POSITIONS
    from fit import scores
    seal = json.loads((HERE/'seal.json').read_text())
    assert sha(HERE/'heads.npz') == seal['heads_sha256']
    assert sha(HERE/'fit_heads.py') == seal['code_sha256']
    assert sha(HERE/'PROTOCOL.md') == seal['protocol_sha256']
    assert sha(PRIOR/'ray_heads.npz') == seal['previous_ray_sha256']
    edits=np.load(HERE/'heads.npz')
    rays=np.load(PRIOR/'ray_heads.npz')
    out, observations={},{}
    with np.load(root/'working/train_dev.npz') as data:
        base_ids=set(data['image_ids'].tolist())
    for seed in SEEDS:
        c=load_inputs(seed,False); model=c['model']
        layer=model.img.readout
        parent=layer.weight.detach().clone()
        T=c['text'].numpy()
        held={}
        all_ids=set(base_ids)
        expected={
            'cohort.npz':c['seal']['binding']['cohort_sha256'],
            'external_512.npz':json.loads((root/'direct/external_source.json').read_text())['prepared_sha']}
        for fname,lo in [('cohort.npz',2304),('external_512.npz',0)]:
            f=root/'working'/fname
            assert sha(f) == expected[fname]
            with np.load(f) as p:
                ids=set(p['image_ids'][lo:].tolist())
                assert len(ids)==512 and ids.isdisjoint(all_ids)
                all_ids.update(ids)
                mask=p['owners']>=lo
                tokens=torch.from_numpy(p['captions'][mask].astype(np.int64))
                images=torch.from_numpy(p['images'][lo:].copy())
                captions=torch.cat([model.txt(x) for x in tokens.split(64)]).numpy()
                held[fname.split('.')[0]]=(images,captions,p['owners'][mask]-lo)
        panels={'dev':(c['images'][2048:],T,c['own']),**held}
        full_text=np.concatenate([v[1] for v in panels.values()])
        assert len(full_text)==6405
        base_mat={}
        base_train=layer(c['keys'][:2048]).numpy()
        train_choice=(base_train@T.T).argmax(1)
        model_rows={}
        for label in ['parent','ray',*(f'n{k}' for k in BUDGETS)]:
            method=parent if label=='parent' else torch.from_numpy(
                rays[f's{seed}_ray'] if label=='ray' else edits[f's{seed}_{label}'])
            layer.weight.copy_(method)
            panels_out={}
            train_raw=layer(c['keys'][:2048]).numpy()
            tr=(train_raw@T.T).argmax(1)
            n=int(label[1:]) if label.startswith('n') else 0
            for p,(image,caps,owners) in panels.items():
                vec=torch.cat([model.img(x) for x in image.split(64)]).numpy()
                sim=vec@caps.T
                if label=='parent':
                    base_mat[p]=sim.copy()
                old=base_mat[p]
                queries=np.setdiff1d(np.arange(len(image)),POSITIONS) if p=='dev' else np.arange(len(image))
                old_choice=old[queries].argmax(1)
                new_choice=sim[queries].argmax(1)
                flips=(old_choice!=new_choice)
                vec_flips=np.any(caps[old_choice]!=caps[new_choice],axis=1)
                observations[f'{seed}_{label}_{p}']=flips.astype(np.uint8)
                i2t=scores(vec,caps,owners)
                row=dict(n_images=len(image),n_captions=len(caps),n_old_queries=len(queries),
                         image_choice_flips=int(flips.sum()),image_choice_direction_flips=int(vec_flips.sum()),
                         caption_choice_flips=int(np.sum(old.argmax(0)!=sim.argmax(0))),
                         paired_bidirectional_r5=float(i2t['mean'][1]))
                if p=='dev':
                    expanded=vec[POSITIONS]@full_text.T
                    idx=np.arange(len(POSITIONS))
                    targets=c['targets']
                    value=expanded[idx,targets].copy()
                    expanded[idx,targets]=-np.inf
                    row['target_strict_hits_expanded']=int((value>expanded.max(1)).sum())
                    row['min_expanded_cosine_gap']=float((value-expanded.max(1)).min())
                    rankstats=[]
                    for j,i in enumerate(POSITIONS):
                        allowed=np.arange(len(T))!=targets[j]
                        candidates=np.where(allowed)[0]
                        top=candidates[np.argsort(-sim[i,allowed],kind='stable')[:5]]
                        rankstats.append(bool((owners[top]==i).any()))
                    row['other_caption_i2t_r5']=float(np.mean(rankstats))
                panels_out[p]=row
            model_rows[label]=dict(panels=panels_out,
                anchor_flips=int(np.sum(tr[:n]!=train_choice[:n])) if n else None,
                other_training_flips=int(np.sum(tr[n:]!=train_choice[n:])),
                n_other_training=len(tr)-n,
                training_output_drift=float(np.square(train_raw.astype(float)-base_train).sum(1).mean()))
        out[seed]=model_rows
    intervals={}
    for p in panels:
        intervals[p]={}
        for k in BUDGETS:
            diff=np.mean([observations[f'{s}_n{k}_{p}'].astype(float)-observations[f'{s}_ray_{p}'] for s in SEEDS],axis=0)
            rng=np.random.default_rng(225194)
            sim=diff[rng.integers(0,len(diff),(5000,len(diff)))].mean(1)
            intervals[p][str(k)]=dict(mean=float(diff.mean()),
                photo_bootstrap_percentile95=np.quantile(sim,[.025,.975]).tolist())
    np.savez_compressed(HERE/'paired.npz',**observations)
    info=dict(rows=out,flips_difference_vs_ray=intervals,seal_sha256=sha(HERE/'seal.json'),
        paired_sha256=sha(HERE/'paired.npz'),score_source_sha256=sha(Path(__file__)))
    (HERE/'results.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
    print(json.dumps(intervals,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('coco_root',type=Path)
    main(p.parse_args().coco_root.resolve())
