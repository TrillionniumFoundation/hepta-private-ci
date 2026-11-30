"""Post hoc coverage strata defined solely by supplied-caption tokens."""
from pathlib import Path
import argparse,json
import numpy as np
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('work',type=Path);w=p.parse_args().work
r=np.load(w/'ranks.npz');qidx=r['req'];target=r['target'];owner=np.load(w/'labels.npz')['owners'];tokens=np.load(w/'blind.npz')['captions'];cnt=np.sum(tokens[target]==1,axis=1)
groups={'zero':cnt==0,'one_or_more':cnt>0,'two_or_more':cnt>=2}
def measure(q,c,vals):
    v=[]
    for j,i in enumerate(qidx):
        m=q==j;t=vals[m];good=owner[c[m]]==i
        if not good.any():v.append(0.);continue
        best=t[good].max();at=t==best;above=(t>best).sum();n=int(at.sum());p=int((at&good).sum());d=max(0,min(n,5-above))
        v.append(1. if n-p<d else float(1-np.prod([(n-p-s)/(n-s) for s in range(d)])))
    return np.array(v)
scores={}
for lab in ('bilateral','equity_k1_chosen','equity_k5_chosen','smoothstep_k1_chosen','smoothstep_k5_chosen'):
    scores[lab]=np.vstack([measure(*[r[f'{s}_{lab}_{i}'] for i in 'qcv']) for s in (17,41,73)]).mean(0)
v=np.load(w/'tfidf.npz')['sim'];top=np.partition(v,-5,axis=1)[:,-5];q,c=np.where(v>=top[:,None]);scores['supplied_caption_tfidf']=measure(q,c,v[q,c])
out={g:dict(requests=int(m.sum()),r5={k:float(v[m].mean()) for k,v in scores.items()}) for g,m in groups.items()}
(H/'oov_results.json').write_text(json.dumps(out,indent=2)+'\n')
