"""Calibrated equity settings shared across all gate shapes; two fixed amplitudes."""
import argparse,json,hashlib,sys
from pathlib import Path
import numpy as np
import torch
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('stage',choices=('score','evaluate'));p.add_argument('compact',type=Path);p.add_argument('--semantic',type=Path);o=p.parse_args();co=o.compact.resolve();se=o.semantic or co/'semantic'
sys.path[:0]=[str(se),str(co),str(co.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs')]
from study import ARMS,SEEDS,npread,enc,sha
from local_rank import active_context,paired_strengths,written,profile
from save_models import load_model
from deploy import PairedImageReadout,PairedTextReadout
from groups import ViewUnion
from equity_memory import LocalEquityReadout
assert sha(H/'CONTROL_PROTOCOL.md')=='e5968ab5b6a2c0f968d84297a26181ee3e366124ca65c590f2261e2b6b3532fb'
def run():
    seal=json.loads((H/'seal.json').read_text());assert all(sha(se/k)==v for k,v in seal['frozen_semantic_files'].items())
    inf=json.loads((H/'novel_full_scored.json').read_text())['bindings']
    assert inf['weights']==sha(H/'novel_full_weights.npz') and inf['input']==sha(H/'novel_features.npz')
    f=npread(H/'novel_features.npz');w=npread(H/'novel_full_weights.npz')
    ids=f['image_ids'].tolist();cids=f['caption_ids'].tolist();plan=seal['panels']['novel_full'];req=np.array([ids.index(i) for i in plan['requests']]);tgt=np.array([cids.index(i) for i in plan['supplied_caption_ids']])
    raw={'img':torch.from_numpy(f['images']),'tok':f['captions'].astype(np.int64)}
    state=npread(se/'semantic_state.npz');policy=json.loads((se/'local_calibration_seal.json').read_text())['seeds'];curve=npread(co/'compact_weights.npz')['curve'];cv=torch.from_numpy(curve)
    out={'req':req,'target':tgt}
    for s in SEEDS:
        model=load_model(co.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs/checkpoints.pt','price',s)
        k,v,t=enc(model,raw);cs,rs,tc,tr,ix=[torch.from_numpy(w[f'{s}_'+q]) for q in ('image_center','image_radius','text_center','text_radius','assignment')]
        ok=tr>0
        i=ViewUnion(model.img.readout,cs,rs,t[tgt],cv,'equity')
        tt=LocalEquityReadout(torch.nn.Identity(),tc,torch.where(ok,tr,torch.ones_like(tr)),torch.empty(0),cv,'equity')
        model.img.readout=PairedImageReadout(i,torch.nn.functional.one_hot(ix,len(tc)).float(),ok)
        model.txt.readout=PairedTextReadout(model.txt.readout,tt,ok)
        _,im,txt=enc(model,raw);base=(im@txt.T).numpy()
        evidence,keep=paired_strengths(raw,req,tgt,v.numpy(),state,s)
        for K in [1,5]:
            c=active_context(base,(i.gates(k)*ok[ix]).numpy(),req,tgt,None,K)
            pol=policy[str(s)]['chosen'][f'equity_k{K}'];cut=np.partition(base,-K,axis=0)[-K]
            for shape in ARMS:
                z=profile(evidence[pol['strength']],keep,pol['threshold'],shape,curve)
                for name,mul in [('half',.5),('full',1.)]:
                    key=f'{s}_{shape}_k{K}_{name}';up=base.copy()
                    up[c['idx']]=written(c,z,pol['amp']*mul).astype(np.float32)
                    pre=base>=cut
                    out[key+'_violations']=np.array(np.any(((up>=cut)!=pre)|(pre&(up!=base)),axis=0).sum())
                    row=up[req].copy();row[np.arange(len(req)),tgt]=-np.inf
                    th=np.partition(row,-5,axis=1)[:,-5];ir,ic=np.where(row>=th[:,None])
                    out[key+'_q']=ir.astype(np.uint16);out[key+'_c']=ic.astype(np.uint16);out[key+'_v']=row[ir,ic]
    pth=H/'matched_rank.npz';np.savez_compressed(pth,**out)
    (H/'matched_score_seal.json').write_text(json.dumps(dict(rank=sha(pth),protocol=sha(H/'CONTROL_PROTOCOL.md'),source=sha(Path(__file__)),input=inf['input'],weights=inf['weights']),indent=2)+'\n')
def evaluate():
    sc=json.loads((H/'matched_score_seal.json').read_text());assert sc['rank']==sha(H/'matched_rank.npz')
    assert sc['source']==sha(Path(__file__))
    out=npread(H/'matched_rank.npz');req=out['req'];tgt=out['target'];own=npread(H/'novel_labels.npz')['owners']
    assert np.array_equal(own[tgt],req);res={};rs={};r5=json.loads((H/'novel_full_results.json').read_text())
    for shape in ARMS:
        for K in (1,5):
            for gain in ('half','full'):
                tag=f'{shape}_k{K}_{gain}';vv=[];viol=0
                for s in SEEDS:
                    key=f'{s}_{tag}';q,c,v=[out[key+'_'+a] for a in 'qcv'];hits=[]
                    for j,i in enumerate(req):
                        m=q==j;good=own[c[m]]==i;va=v[m]
                        if not good.any():hits.append(0.);continue
                        lev=va[good].max();above=(va>lev).sum();at=va==lev;n=int(at.sum());pos=int((at&good).sum());d=min(n,max(0,5-above))
                        hits.append(1. if n-pos<d else float(1-np.prod([(n-pos-u)/(n-u) for u in range(d)])))
                    vv.append(hits);viol+=int(out[key+'_violations'])
                assert viol==0;rs[tag]=np.array(vv);res[tag]=dict(r5=float(np.mean(vv)),violations=viol)
                if shape=='equity' and gain=='full':assert res[tag]['r5']==r5['metrics'][f'equity_k{K}_selected']['r5']
    dr=np.random.default_rng(20261130).integers(0,len(req),size=(10000,len(req)))
    for tag,z in rs.items():
        _,k,g=tag.split('_');d=(z-rs[f'equity_{k}_{g}']).mean(0)
        res[tag].update(versus_equity=float(d.mean()),paired_ci=np.quantile(d[dr].mean(1),[.025,.975]).tolist())
    (H/'matched_results.json').write_text(json.dumps(dict(rows=res,rank=sc['rank']),indent=2)+'\n')
torch.set_num_threads(1)
with torch.inference_mode():run() if o.stage=='score' else evaluate()
