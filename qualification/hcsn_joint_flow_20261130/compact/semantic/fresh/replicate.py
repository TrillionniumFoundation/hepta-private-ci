"""Blinded normal-entry-point bilateral enrollment and fixed-order candidate ranking.
The score stage receives only inputs and the predeclared request pairs. Ownership labels
are used only in the separate evaluate stage on a cryptographically bound rank packet.
"""
import argparse,hashlib,json,sys
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
H=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('stage',choices=('score','evaluate'));ap.add_argument('panel',choices=('previous','cache_disjoint','novel_full'));ap.add_argument('root',type=Path);ap.add_argument('compact',type=Path);ap.add_argument('--semantic',type=Path)
opt=ap.parse_args();root=opt.root.resolve();compact=opt.compact.resolve();old=opt.semantic or compact/'semantic'
sys.path[:0]=[str(old),str(compact),str(compact.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs')]
from local_rank import active_context,paired_strengths,written,profile
from study import npread,enc,sha,SEEDS,ARMS
from views import key_bank,views
from deploy import PairedImageReadout,PairedTextReadout,load_bilateral
from groups import ViewUnion
from bilateral import directions_and_floors
from equity_memory import LocalEquityReadout
from save_models import load_model
seal=json.loads((H/'seal.json').read_text()); panel=seal['panels'][opt.panel]
assert sha(H/'seal.json')=='6aa5e448894f7d82095aba886295bb64dc3436127be24c4272d8a67cb3c0da89'
assert all(sha(old/k)==v for k,v in seal['frozen_semantic_files'].items())
torch.set_num_threads(1)
def savej(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def rank_packet(base,out,req,target,pack,tag):
    # Complete tie groups through rank 10 suffice for exactly tie-averaged R@1,5,10.
    rows=out[req].copy();idx=np.arange(len(rows));v=rows[idx,target].copy()
    rows[idx,target]=-np.inf
    pack[tag+'_strict']=v>rows.max(1)
    cuts=np.partition(rows,-10,axis=1)[:,-10:]
    ir,ic=np.where(rows>=cuts.min(1)[:,None]);pack[tag+'_q']=ir.astype(np.uint16)
    pack[tag+'_c']=ic.astype(np.uint16);pack[tag+'_v']=rows[ir,ic].astype(np.float32)
    pack[tag+'_forward']=out.argmax(1).astype(np.uint16)
    pack[tag+'_reverse']=out.argmax(0).astype(np.uint16)
    for k in (1,5):
        val=np.partition(base,-k,axis=0)[-k];pre=base>=val
        pack[tag+f'_changes{k}']=np.any(((out>=val)!=pre)|(pre&(out!=base)),axis=0)
def score():
    f=npread(H/(opt.panel+'_features.npz') if opt.panel!='novel_full' else H/'novel_features.npz')
    assert set(f)=={'images','captions','image_ids','caption_ids'}
    assert f['image_ids'].tolist()==panel['ids']
    req=np.array([panel['ids'].index(i) for i in panel['requests']])
    cid=f['caption_ids'].tolist();target=np.array([cid.index(i) for i in panel['supplied_caption_ids']])
    data=dict(img=torch.from_numpy(f['images']),tok=f['captions'].astype(np.int64))
    train=np.load(root/'working/train_dev.npz',allow_pickle=False);ids=train['image_ids'][:2048].tolist()
    assert not (set(f['image_ids'])&set(ids))
    train_data={'img':torch.from_numpy(train['images'][:2048]),'tok':train['captions'][train['owners']<2048].astype(np.int64)}
    source=compact.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs/checkpoints.pt'
    assert sha(source)=='6c7a317a788fc7a748cfcb433fa3d092fdc92b7e3a660b4cafd0ead7e4582496'
    assert sha(root/'working/train_dev.npz')==json.loads((old/'calibration_seal.json').read_text())['training_archive']
    coeff=npread(compact/'compact_weights.npz')['curve'];curve=torch.from_numpy(coeff)
    state=npread(old/'semantic_state.npz');policy=json.loads((old/'local_calibration_seal.json').read_text())
    info={};pack={'req':req,'target':target,'capids':f['caption_ids'],'imageids':f['image_ids']};weights={}
    for seed in SEEDS:
        st=perf_counter();model=load_model(source,'price',seed)
        pk,_,pt=enc(model,train_data);k,vis,txt=enc(model,data);native=(vis@txt.T).numpy()
        normal,_=key_bank(model.img,data['img'][req]);mirror,_=key_bank(model.img,views(data['img'][req])['horizontal'])
        centers=torch.cat((normal,mirror));o=torch.arange(len(req)).repeat(2)
        dist=torch.cdist(centers,centers,compute_mode='donot_use_mm_for_euclid_dist');dist.masked_fill_(o[:,None]==o[None,:],float('inf'))
        rad=torch.minimum(.49*dist.min(1).values,.95*torch.cdist(centers,pk,compute_mode='donot_use_mm_for_euclid_dist').min(1).values)
        assert (rad>0).all(), 'conflicting visual enrollment aborts panel, no replacement'
        tc,ix,tr=directions_and_floors(txt[target],pt);enabled=tr>0;assignment=torch.nn.functional.one_hot(ix,len(tc)).float()
        img=ViewUnion(model.img.readout,centers,rad,txt[target],curve,'equity')
        txtgate=LocalEquityReadout(torch.nn.Identity(),tc,torch.where(enabled,tr,torch.ones_like(tr)),torch.empty(0),curve,'equity')
        assert not img.gates(pk).any() and all(not (txtgate.gates(x)*enabled).any() for x in pt.split(256))
        model.img.readout=PairedImageReadout(img,assignment,enabled);model.txt.readout=PairedTextReadout(model.txt.readout,txtgate,enabled)
        k2,vi,tx=enc(model,data);base=(vi@tx.T).numpy()
        gates=(img.gates(k2)*enabled[ix]).numpy()
        assert (np.sum(gates>0,axis=1)<=1).all()
        weights.update({f'{seed}_{key}':value.numpy() for key,value in dict(image_center=centers,image_radius=rad,text_center=tc,text_radius=tr,assignment=ix).items()})
        detail={'disabled':int((~enabled[ix]).sum()),'image_radius_median':float(rad.median()),'image_radius_min':float(rad.min()),'text_radius_min':float(tr.min()),'active_unknown_images':int(np.count_nonzero(gates[np.setdiff1d(np.arange(len(base)),req)].max(1)>0)),'unique_text_rays':len(tc)}
        if opt.panel=='previous':
            expected=npread(compact/'group_weights.npz')
            correct=load_bilateral(seed);_,ev,et=enc(correct,data);frozen=(ev@et.T).numpy()
            detail.update(score_rebuild_max_abs=float(abs(base-frozen).max()),score_rebuild_nonidentical=int(np.count_nonzero(base!=frozen)),rebuild_center_max_abs=float(np.abs(expected[f'{seed}_center']-centers.numpy()).max()),rebuild_radius_max_abs=float(np.abs(expected[f'{seed}_radius']-rad.numpy()).max()))
            assert detail['score_rebuild_max_abs']<2e-6
        mat,allowed=paired_strengths(data,req,target,vis.numpy(),state,seed)
        rank_packet(base,native,req,target,pack,f'{seed}__parent');rank_packet(base,base,req,target,pack,f'{seed}__bilateral')
        for K in (1,5):
            c=active_context(base,gates,req,target,None,K)
            for kind in ARMS:
                fpol=policy['seeds'][str(seed)]['chosen'][f'{kind}_k{K}']
                for nm in ('lex','paired'):
                    q=profile(mat[nm],allowed,fpol['threshold'],kind,coeff)
                    val=written(c,q,fpol['amp']);out=base.copy();out[c['idx']]=val.astype(np.float32)
                    rank_packet(base,out,req,target,pack,f'{seed}__{kind}_k{K}_{nm}')
        detail['seconds']=perf_counter()-st;info[str(seed)]=detail;print(opt.panel,seed,detail,flush=True)
    p=H/(opt.panel+'_rank.npz');np.savez_compressed(p,**pack);w=H/(opt.panel+'_weights.npz');np.savez_compressed(w,**weights)
    savej(H/(opt.panel+'_scored.json'),dict(seeds=info,bindings={'rank':sha(p),'weights':sha(w),'input':sha(H/('novel_features.npz' if opt.panel=='novel_full' else opt.panel+'_features.npz')),'study_code':sha(Path(__file__)),'protocol':sha(H/'seal.json'),'curve':sha(compact/'compact_weights.npz'),'backbone':sha(source)}))
def evaluate():
    recorded=json.loads((H/(opt.panel+'_scored.json')).read_text());p=H/(opt.panel+'_rank.npz')
    assert sha(p)==recorded['bindings']['rank']
    pp=npread(p);owners=npread(H/('novel_labels.npz' if opt.panel=='novel_full' else opt.panel+'_labels.npz'))['owners']
    req=pp['req'];tar=pp['target'];assert np.array_equal(owners[tar],req)
    assert all(pp['capids'][tar[j]]==pp['capids'][owners==q].min() for j,q in enumerate(req))
    pol=json.loads((old/'local_calibration_seal.json').read_text())
    arms={}
    for seed in SEEDS:
        ridx=np.setdiff1d(np.arange(len(panel['ids'])),req);tidx=~np.isin(owners,req)
        tags=['parent','bilateral']+[f'{kind}_k{k}_{nm}' for kind in ARMS for k in (1,5) for nm in ('lex','paired','selected')]
        for label in tags:
            nm=label
            if label.endswith('_selected'):
                prefix=label.removesuffix('_selected');nm=prefix+'_'+pol['seeds'][str(seed)]['chosen'][prefix]['strength']
            tag=f'{seed}__{nm}';bil=f'{seed}__bilateral';parent=f'{seed}__parent'
            irq,ic,sv=(pp[tag+s] for s in ['_q','_c','_v']);assert len(owners)==len(pp[tag+'_reverse'])
            rb={k:[] for k in (1,5,10)}
            for j,image in enumerate(req):
                mask=irq==j;v=sv[mask];c=ic[mask];good=owners[c]==image
                if good.any():
                    lev=v[good].max();above=np.sum(v>lev);equal=v==lev;n=np.sum(equal);ng=np.sum(good&equal)
                for k in rb:
                    d=min(n,max(0,k-above)) if good.any() else 0
                    h=0 if not d else 1 if n-ng<d else 1-np.prod([1-ng/(n-ii) for ii in range(d)])
                    rb[k].append(float(h))
            recon={f'r{k}':v for k,v in rb.items()}
            recon.update(strict=int(pp[tag+'_strict'].sum()),unknown_forward_flips_vs_bilateral=int(np.sum(pp[tag+'_forward'][ridx]!=pp[bil+'_forward'][ridx])),unknown_forward_flips_vs_parent=int(np.sum(pp[tag+'_forward'][ridx]!=pp[parent+'_forward'][ridx])),old_reverse_flips_vs_bilateral=int(np.sum(pp[tag+'_reverse'][tidx]!=pp[bil+'_reverse'][tidx])),old_reverse_flips_vs_parent=int(np.sum(pp[tag+'_reverse'][tidx]!=pp[parent+'_reverse'][tidx])),top1_all_changed=int(pp[tag+'_changes1'].sum()),top5_all_changed=int(pp[tag+'_changes5'].sum()))
            arms.setdefault(label,{})[str(seed)]=recon
    rng=np.random.default_rng(20261130);ix=rng.integers(0,len(req),size=(10000,len(req)))
    summary={}
    for label,res in arms.items():
        r={}
        for k in ('r1','r5','r10'):
            z=np.array([v[k] for v in res.values()])
            base=np.array([v[k] for v in arms['bilateral'].values()]);d=(z-base).mean(0)
            r[k]=float(z.mean());r[k+'_delta']=float(d.mean());r[k+'_ci']=np.quantile(d[ix].mean(1),[.025,.975]).tolist()
        for key in res[str(SEEDS[0])]:
            if not key.startswith('r'):r[key]=sum(x[key] for x in res.values())
        if label.endswith('_selected') and not label.startswith('equity'):
            kval=label.split('_')[1];eq=np.array([v['r5'] for v in arms['equity_'+kval+'_selected'].values()])
            z=np.array([v['r5'] for v in res.values()]);d=(z-eq).mean(0)
            r['vs_equity_ci']=np.quantile(d[ix].mean(1),[.025,.975]).tolist();r['vs_equity']=float(d.mean())
        summary[label]=r
    if opt.panel=='previous':
        ref=json.loads((old/'local_held_results.json').read_text())['summary']
        for label in [l for l in arms if l in ('bilateral',) or l.endswith('_selected')]:
            expected=ref[label.replace('_selected','')]
            assert abs(summary[label]['r5']-expected['r5'])<1e-8 and summary[label]['strict']==expected['strict_sum'],(label,summary[label],expected)
    savej(H/(opt.panel+'_results.json'),dict(panel=opt.panel,images=len(panel['ids']),captions=len(owners),enrolled=len(req),unknown=len(ridx),captions_of_unknown=int(tidx.sum()),binding=recorded['bindings']['rank'],metrics=summary,per_seed=arms))
    for l,v in summary.items():
        if l.endswith('selected') or l in ('parent','bilateral'):print(l,v['r5'],v['r5_delta'],v['r5_ci'],v['strict'],v['unknown_forward_flips_vs_bilateral'],v['top5_all_changed'],flush=True)
with torch.inference_mode():
    score() if opt.stage=='score' else evaluate()
