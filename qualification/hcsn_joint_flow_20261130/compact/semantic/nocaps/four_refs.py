"""Exactly 4 other positives for each image, fully unchanged 5120-candidate competition."""
from pathlib import Path
import argparse,hashlib,json
import numpy as np
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('work',type=Path);o=p.parse_args();w=o.work
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
assert sha(H/'FOUR_REFERENCES.md')=='97354181b476f06b7010e0bc0143990b8c09ece407383b5dcc488846aa4ef817'
assert json.loads((H/'score_receipt.json').read_text())['rank_sha']==sha(w/'ranks.npz')
records=np.load(w/'ranks.npz');req=records['req'];tgt=records['target']
own=np.load(w/'labels.npz')['owners'];cid=np.load(w/'blind.npz')['caption_ids']
positives=[]
for j,i in enumerate(req):
    valid=np.flatnonzero((own==i)&(np.arange(len(own))!=tgt[j]));assert len(valid)==9
    positives.append(valid[np.argsort(cid[valid])[:4]])
def hits(q,c,v):
    scores=[]
    for j,pos in enumerate(positives):
        mask=q==j;vals=v[mask];good=np.isin(c[mask],pos)
        if not good.any():scores.append(0.);continue
        lev=vals[good].max();at=vals==lev;above=(vals>lev).sum();n=int(at.sum());p=int((good&at).sum());d=min(n,max(0,5-above))
        scores.append(1. if n-p<d else float(1-np.prod([(n-p-i)/(n-i) for i in range(d)])))
    return scores
vals={}
for lab in ['bilateral']+[f'{k}_k{l}_chosen' for k in ('equity','square','smoothstep') for l in (1,5)]:
    vals[lab]=np.array([hits(*[records[f'{s}_{lab}_{k}'] for k in 'qcv']) for s in (17,41,73)])
d=np.load(w/'tfidf.npz');sim=d['sim'];threshold=np.partition(sim,-5,axis=1)[:,-5];q,c=np.where(sim>=threshold[:,None]);vals['supplied_caption_tfidf']=np.tile(hits(q,c,sim[q,c]),(3,1))
rng=np.random.default_rng(20261130);draw=rng.integers(0,len(req),size=(10000,len(req)));out={}
for lab,v in vals.items():
    d=(v-vals['bilateral']).mean(0)
    out[lab]=dict(r5=float(v.mean()),paired_delta=float(d.mean()),paired95=np.quantile(d[draw].mean(1),[.025,.975]).tolist())
(H/'four_results.json').write_text(json.dumps(dict(candidates=len(own),positive_per_request=4,rows=out),indent=2)+'\n')
