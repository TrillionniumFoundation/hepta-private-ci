"""Extend two unit embeddings with smooth address coordinates and orthogonal slack."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from equity_memory import LocalEquityReadout
from groups import ViewUnion
from run import HERE,digest
from views import views,key_bank


def lift(unit,gate,image_side):
    angle=gate*(np.pi/2)
    active=angle.sin()
    slack=angle.sum(1,keepdim=True).cos()
    zero=torch.zeros_like(slack)
    pad=(slack,zero) if image_side else (zero,slack)
    return torch.cat([.5*unit,np.sqrt(.75)*active,*[np.sqrt(.75)*x for x in pad]],1)


def directions_and_floors(t,train):
    center,inv=torch.unique(t,sorted=True,dim=0,return_inverse=True)
    d=torch.cdist(center,center,compute_mode='donot_use_mm_for_euclid_dist')
    d.fill_diagonal_(float('inf'))
    nearest=torch.full((len(center),),float('inf'))
    for batch in train.split(512):
        nearest=torch.minimum(nearest,torch.cdist(center,batch,compute_mode='donot_use_mm_for_euclid_dist').min(1).values)
    r=torch.minimum(.49*d.min(1).values,.95*nearest)
    return center,inv,r


@torch.inference_mode()
def run(root):
    torch.set_num_threads(1)
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs,SEEDS
    from fit import scores
    prev=json.loads((HERE/'view_results.json').read_text())
    group=json.loads((HERE/'group_results.json').read_text())
    assert digest(HERE/'group_weights.npz')==group['weights_sha']
    curve=torch.from_numpy(np.load(HERE/'compact_weights.npz')['curve'])
    weights=np.load(HERE/'group_weights.npz')
    out={};saved={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False);model=ctx['model'];base=model.img.readout
        panel=[];imgids=[];capids=[];owners=[];texts=[]
        for fn,lo in [('cohort.npz',2304),('external_512.npz',0)]:
            file=root/'working'/fn
            expected=ctx['seal']['binding']['cohort_sha256'] if lo else json.loads((root/'direct/external_source.json').read_text())['prepared_sha']
            assert digest(file)==expected
            with np.load(file) as data:
                mask=data['owners']>=lo
                owners.extend((data['owners'][mask]-lo+len(imgids)).tolist())
                panel.append(torch.from_numpy(data['images'][lo:].copy()))
                imgids.extend(data['image_ids'][lo:].tolist())
                capids.extend(data['caption_ids'][mask].tolist())
                word=torch.from_numpy(data['captions'][mask].astype(np.int64))
                texts.append(torch.cat([model.txt(x) for x in word.split(64)]))
        path=root/'working/train_dev.npz'
        assert digest(path)==ctx['seal']['binding']['prepared_train_dev']
        with np.load(path) as data:
            mask=data['owners']<2048
            word=torch.from_numpy(data['captions'][mask].astype(np.int64))
            protected=torch.cat([model.txt(x) for x in word.split(64)])
        owners=np.array(owners);t=torch.cat(texts);images=torch.cat(panel)
        k,img=key_bank(model.img,images);sim0=img@t.T
        seq=np.array([imgids.index(i) for i in prev['rows'][str(seed)]['ordered_image_ids']])
        target=np.array([capids.index(i) for i in prev['rows'][str(seed)]['target_caption_ids']])
        unique,idx,radius=directions_and_floors(t[target],protected)
        enabled=radius>0;eligible=enabled[idx]
        old_image=np.setdiff1d(np.arange(len(images)),seq)
        old_caption=np.flatnonzero(~np.isin(owners,seq))
        old_text_by_id=np.setdiff1d(np.arange(len(t)),target)
        ic=torch.from_numpy(weights[f'{seed}_center'])
        ir=torch.from_numpy(weights[f'{seed}_radius'])
        txtinv=torch.nn.functional.one_hot(idx,num_classes=len(unique)).float()
        # The encoder already emits unit directions; baseline and lifted scores use these native outputs.
        inp=views(images[seq]);inp['shuffled']=inp['native'][:,np.random.default_rng(119).permutation(16)]
        keys={name:key_bank(model.img,x)[0] for name,x in inp.items()}
        rows={}
        for name in ('parent','image_only','bilateral','bilateral_square'):
            tag='square' if name=='bilateral_square' else 'equity'
            img_gate=ViewUnion(base,ic,ir,t[target],curve,tag)
            text_gate=LocalEquityReadout(nn.Identity(),unique,torch.where(enabled,radius,torch.ones_like(radius)),
                torch.empty(0),curve,tag)
            def encode_i(q):
                y=torch.nn.functional.normalize(base(q))
                g=(img_gate.gates(q)@txtinv)*enabled
                if name=='image_only':return torch.nn.functional.normalize(img_gate(q)),g
                if name=='parent':return y,g
                return lift(y,g,True),g
            h=text_gate.gates(t)*enabled
            assert all((text_gate.gates(x)*enabled).count_nonzero()==0 for x in protected.split(128))
            docs=t if name in ('parent','image_only') else lift(t,h,False)
            vec,g=encode_i(k)
            sim=vec@docs.T
            if name=='parent':sim0=sim.clone()
            got=scores(vec.numpy(),docs.numpy(),owners)
            semantic=[]
            for j,i in enumerate(seq):
                allowed=np.arange(len(t))!=target[j]
                positive=owners[allowed]==i
                lev=float(sim[i,allowed][positive].max())
                vals=sim[i,allowed].numpy()
                semantic.append(dict(greater=int((vals>lev).sum()),equal=int((vals==lev).sum()),
                    positives_tied=int(np.sum((vals==lev)&positive))))
            from math import comb
            def hit(z):
                eq=z['equal'];p=z['positives_tied'];draw=min(eq,max(0,5-z['greater']))
                return 1-comb(eq-p,draw)/comb(eq,draw) if draw<=eq-p else 1.
            byview={}
            for label,q in keys.items():
                y,_=encode_i(q);s=y@docs.T;iy=torch.arange(len(q))
                best=s[iy,target].clone();s[iy,target]=-float('inf')
                margin=best-s.amax(1)
                byview[label]=dict(strict=int((margin>0).sum()),top_within_2e_6=int((margin>=-2e-6).sum()))
            check={}
            if name.startswith('bilateral'):
                ideal=.25*sim0+.75*(g*(np.pi/2)).sin()@(h*(np.pi/2)).sin().T
                null_i=g.amax(1)==0;null_t=h.amax(1)==0
                check=dict(factor_error=float((ideal-sim).abs().max()),
                    untouched_query_scores_max_error=float((sim[null_i]-.25*sim0[null_i]).abs().max()),
                    untouched_caption_scores_max_error=float((sim[:,null_t]-.25*sim0[:,null_t]).abs().max()),
                    image_norm_error=float((vec.norm(dim=1)-1).abs().max()),
                    text_norm_error=float((docs.norm(dim=1)-1).abs().max()),
                    old_text_queries_in_gate=int((~null_t[old_caption]).sum()),
                    old_image_queries_in_gate=int((~null_i[old_image]).sum()))
            rows[name]=dict(views=byview,qualifications=check,dimension=vec.shape[1],
                old_image_flips=int((sim[old_image].argmax(1)!=sim0[old_image].argmax(1)).sum()),
                old_images=len(old_image),old_caption_flips=int((sim[:,old_caption].argmax(0)!=sim0[:,old_caption].argmax(0)).sum()),
                old_captions=len(old_caption),all_non_target_caption_id_flips=int((sim[:,old_text_by_id].argmax(0)!=sim0[:,old_text_by_id].argmax(0)).sum()),
                non_target_caption_ids=len(old_text_by_id),i2t_r5=got['image_to_text'][1],t2i_r5=got['text_to_image'][1],
                bidirectional_r5=float(got['mean'][1]),other_same_image_caption_r5=np.mean([hit(z) for z in semantic]))
        saved.update({f'{seed}_text_center':unique.numpy(),f'{seed}_text_radius':radius.numpy(),
            f'{seed}_class':idx.numpy()})
        out[seed]=dict(target_requests=len(seq),unique_target_vectors=len(unique),
            n_blocked=int((~eligible).sum()),train_caption_count=len(protected),rows=rows)
    np.savez_compressed(HERE/'bilateral_weights.npz',**saved)
    info=dict(seeds=out,weights_sha=digest(HERE/'bilateral_weights.npz'),image_state_sha=digest(HERE/'group_weights.npz'),
        protocol_sha=digest(HERE/'BILATERAL_PROTOCOL.md'),code_sha=digest(Path(__file__)))
    (HERE/'bilateral_results.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('coco_root',type=Path)
    run(a.parse_args().coco_root.resolve())
