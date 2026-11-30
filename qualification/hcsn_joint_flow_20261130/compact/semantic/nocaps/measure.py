"""Freeze noCaps float32 ranks without target owners; evaluate them in a separate invocation."""
import argparse,hashlib,json,sys
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('stage',choices=('score','eval'));p.add_argument('work',type=Path);p.add_argument('compact',type=Path);p.add_argument('parent_packet',type=Path);o=p.parse_args()
w=o.work.resolve();co=o.compact.resolve();se=co/'semantic';old=o.parent_packet.resolve();back=co.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs'
sys.path[:0]=[str(se),str(co),str(back)]
from study import SEEDS,ARMS,npread,enc,sha
from local_rank import active_context,paired_strengths,written,profile
from views import views,key_bank
from bilateral import directions_and_floors
from deploy import PairedImageReadout,PairedTextReadout
from groups import ViewUnion
from equity_memory import LocalEquityReadout
from save_models import load_model
save=lambda p,data:p.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
roster=json.loads((H/'roster.json').read_text());a=json.loads((H/'acquisition.json').read_text());assert sha(H/'roster.json')=='8926de30599868cae0487089a136ed5e715b18264dc611c91436bb0e9d3ff3fb'
def store_rank(state,tag,base,out,req,target):
    rows=out[req].copy();idx=np.arange(len(req));v=rows[idx,target].copy();rows[idx,target]=-np.inf
    state[tag+'_strict']=v>rows.max(1)
    top=np.partition(rows,-10,axis=1)[:,-10];q,c=np.where(rows>=top[:,None])
    state[tag+'_q']=q.astype(np.uint8);state[tag+'_c']=c.astype(np.uint16);state[tag+'_v']=rows[q,c]
    state[tag+'_fw']=out.argmax(1).astype(np.uint16);state[tag+'_rv']=out.argmax(0).astype(np.uint16)
    for K in (1,5):
        kth=np.partition(base,-K,axis=0)[-K];before=base>=kth
        state[tag+f'_viol{K}']=np.any(((out>=kth)!=before)|(before&(out!=base)),axis=0)
def score():
    assert sha(w/'blind.npz')==a['blind_sha']
    f=npread(w/'blind.npz');assert set(f)=={'images','captions','image_ids','caption_ids'}
    ids=f['image_ids'].tolist();assert ids==roster['ids'];req=np.array([ids.index(i) for i in roster['requests']]);cc=f['caption_ids'].tolist()
    tgt=np.array([cc.index(i) for i in roster['supplied_caption_ids']]);d={'img':torch.from_numpy(f['images']),'tok':f['captions'].astype(np.int64)}
    train=npread(old/'train_dev.npz');assert sha(old/'train_dev.npz')==json.loads((se/'calibration_seal.json').read_text())['training_archive']
    td={'img':torch.from_numpy(train['images'][:2048]),'tok':train['captions'][train['owners']<2048].astype(np.int64)}
    initial=json.loads((old/'seal.json').read_text())
    assert all(sha(se/k)==v for k,v in initial['frozen_semantic_files'].items())
    curve=npread(co/'compact_weights.npz')['curve'];cv=torch.from_numpy(curve);state=npread(se/'semantic_state.npz');policies=json.loads((se/'local_calibration_seal.json').read_text())['seeds']
    assert sha(back/'checkpoints.pt')=='6c7a317a788fc7a748cfcb433fa3d092fdc92b7e3a660b4cafd0ead7e4582496' and sha(co/'compact_weights.npz')=='6804b6f76b799819fd1cece6c1052a98ce57e36822662d4002462556c148e4fc'
    pack={'req':req,'target':tgt};log={}
    for s in SEEDS:
        st=perf_counter();model=load_model(back/'checkpoints.pt','price',s)
        pk,_,pt=enc(model,td);key,vis,t=enc(model,d);native=(vis@t.T).numpy()
        kn,_=key_bank(model.img,d['img'][req]);kh,_=key_bank(model.img,views(d['img'][req])['horizontal'])
        centers=torch.cat((kn,kh));ixv=torch.arange(len(req)).repeat(2)
        dist=torch.cdist(centers,centers,compute_mode='donot_use_mm_for_euclid_dist');dist.masked_fill_(ixv[:,None]==ixv[None,:],float('inf'))
        rr=torch.minimum(.49*dist.min(1).values,.95*torch.cdist(centers,pk,compute_mode='donot_use_mm_for_euclid_dist').min(1).values)
        if not (rr>0).all():raise ValueError('visual collision; frozen protocol forbids discarding/replacing a request')
        tcu,ix,tr=directions_and_floors(t[tgt],pt);ok=tr>0;assignment=torch.nn.functional.one_hot(ix,len(tcu)).float()
        gg=ViewUnion(model.img.readout,centers,rr,t[tgt],cv,'equity')
        gt=LocalEquityReadout(torch.nn.Identity(),tcu,torch.where(ok,tr,torch.ones_like(tr)),torch.empty(0),cv,'equity')
        assert not gg.gates(pk).any() and all(not (gt.gates(x)*ok).any() for x in pt.split(256))
        model.img.readout=PairedImageReadout(gg,assignment,ok);model.txt.readout=PairedTextReadout(model.txt.readout,gt,ok)
        q,vi,tx=enc(model,d);base=(vi@tx.T).numpy();gates=(gg.gates(q)*ok[ix]).numpy()
        assert (np.sum(gates>0,axis=1)<=1).all()
        mats,allow=paired_strengths(d,req,tgt,vis.numpy(),state,s)
        store_rank(pack,f'{s}_parent',base,native,req,tgt);store_rank(pack,f'{s}_bilateral',base,base,req,tgt)
        log[str(s)]=dict(disabled=int((~ok[ix]).sum()),image_radius_min=float(rr.min()),image_radius_median=float(rr.median()),request_text_rays=len(tcu),unknown_images_inside_support=int(np.count_nonzero(gates[np.setdiff1d(np.arange(len(base)),req)].max(1)>0)),training_images=2048,training_captions=len(pt),supplied_token_duplicate_rows_excluded_from_promotion=int((~allow).sum()))
        for k in (1,5):
            cx=active_context(base,gates,req,tgt,None,k);eq=policies[str(s)]['chosen'][f'equity_k{k}']
            for kind in ARMS:
                independent=policies[str(s)]['chosen'][f'{kind}_k{k}']
                for cat,cfg,mult in [('chosen',independent,1.),('matched_half',eq,.5),('matched_full',eq,1.)]:
                    z=profile(mats[cfg['strength']],allow,cfg['threshold'],kind,curve)
                    y=written(cx,z,cfg['amp']*mult);out=base.copy();out[cx['idx']]=y.astype(np.float32)
                    store_rank(pack,f'{s}_{kind}_k{k}_{cat}',base,out,req,tgt)
        log[str(s)]['cpu_wall_seconds']=perf_counter()-st;print(s,log[str(s)],flush=True)
    dest=w/'ranks.npz';np.savez_compressed(dest,**pack)
    save(H/'score_receipt.json',dict(seeds=log,rank_sha=sha(dest),feature_sha=a['blind_sha'],code_sha=sha(Path(__file__)),protocol_sha=sha(H/'PROTOCOL.md'),roster_sha=sha(H/'roster.json'),policy_sha=sha(se/'local_calibration_seal.json'),semantic_state_sha=sha(se/'semantic_state.npz')))
def eval_():
    rec=json.loads((H/'score_receipt.json').read_text())
    assert rec['code_sha']==sha(Path(__file__)) and rec['rank_sha']==sha(w/'ranks.npz') and a['label_sha']==sha(w/'labels.npz')
    rows=npread(w/'ranks.npz');owner=npread(w/'labels.npz')['owners'];req=rows['req'];tgt=rows['target']
    assert len(req)==128 and np.array_equal(np.bincount(owner),np.full(len(roster['ids']),10)) and np.array_equal(owner[tgt],req)
    labels=['parent','bilateral']+[f'{kind}_k{K}_{cat}' for kind in ARMS for K in (1,5) for cat in ('chosen','matched_half','matched_full')]
    oldcap=~np.isin(owner,req);oldim=np.setdiff1d(np.arange(len(roster['ids'])),req);arms={}
    for lab in labels:
        recs={}
        for s in SEEDS:
            k=f'{s}_{lab}';q,c,v=[rows[k+'_'+a] for a in 'qcv'];hits={i:[] for i in (1,5,10)}
            for j,i in enumerate(req):
                mask=q==j;vv=v[mask];pos=owner[c[mask]]==i
                if pos.any():
                    best=vv[pos].max();above=int((vv>best).sum());at=vv==best;n=int(at.sum());p=int((at&pos).sum())
                for L in hits:
                    draw=max(0,min(n,L-above)) if pos.any() else 0
                    h=0. if not draw else 1. if n-p<draw else float(1-np.prod([(n-p-h)/(n-h) for h in range(draw)]))
                    hits[L].append(h)
            met={f'r{K}':a for K,a in hits.items()};met.update(strict=int(rows[k+'_strict'].sum()),old_fwd_vs_bilateral=int(np.sum(rows[k+'_fw'][oldim]!=rows[f'{s}_bilateral_fw'][oldim])),old_fwd_vs_parent=int(np.sum(rows[k+'_fw'][oldim]!=rows[f'{s}_parent_fw'][oldim])),old_reverse_vs_parent=int(np.sum(rows[k+'_rv'][oldcap]!=rows[f'{s}_parent_rv'][oldcap])),old_reverse_vs_bilateral=int(np.sum(rows[k+'_rv'][oldcap]!=rows[f'{s}_bilateral_rv'][oldcap])),reverse_top1_boundary_changes=int(rows[k+'_viol1'].sum()),reverse_top5_boundary_changes=int(rows[k+'_viol5'].sum()))
            recs[str(s)]=met
        arms[lab]=recs
    draw=np.random.default_rng(20261130).integers(0,len(req),size=(10000,len(req)))
    result={}
    for lab,srows in arms.items():
        item={};metrics=srows[str(SEEDS[0])]
        for key in metrics:
            if key not in ('r1','r5','r10'):
                item[key]=sum(z[key] for z in srows.values());continue
            scores=np.array([z[key] for z in srows.values()]);bil=np.array([z[key] for z in arms['bilateral'].values()]);d=(scores-bil).mean(0)
            item[key]=float(scores.mean());item[key+'_paired_delta']=float(d.mean());item[key+'_paired_ci']=np.quantile(d[draw].mean(1),[.025,.975]).tolist()
            if key=='r5':
                item['r5_by_seed']=scores.mean(1).tolist()
                if lab not in ('parent','bilateral'):
                    eq='equity_'+lab.split('_',1)[1];b=np.array([z[key] for z in arms[eq].values()]);d=(scores-b).mean(0)
                    item['versus_equity']=float(d.mean());item['versus_equity_ci']=np.quantile(d[draw].mean(1),[.025,.975]).tolist()
        result[lab]=item
    save(H/'results.json',dict(images=len(roster['ids']),captions=len(owner),enrolled_images=len(req),provided_captions=len(tgt),alternative_captions=int(np.isin(owner,req).sum()-len(tgt)),unrequested_images=len(oldim),unrequested_captions=int(oldcap.sum()),seeds=list(SEEDS),receipt=rec['rank_sha'],rows=result))
    for key,x in result.items():
        if key in ('parent','bilateral') or key.endswith('chosen'):print(key,x['r5'],x['r5_paired_ci'],x['strict'],x['reverse_top5_boundary_changes'])
torch.set_num_threads(1)
with torch.inference_mode():score() if o.stage=='score' else eval_()
