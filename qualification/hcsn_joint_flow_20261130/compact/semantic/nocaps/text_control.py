"""Known-request TF-IDF comparison with the same query and candidate identities."""
import argparse,hashlib,json,sys
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('stage',choices=('score','eval'));p.add_argument('work',type=Path);p.add_argument('semantic',type=Path);o=p.parse_args()
sys.path.insert(0,str(o.semantic));from study import document_codes,npread,sha
assert sha(H/'TEXT_CONTROL.md')=='81bb7eb0ff65d66ad5bd6c1c11fe5c56f6a8b5043c362bfba2d0385343885f54'
r=json.loads((H/'roster.json').read_text());w=o.work;file=w/'tfidf.npz'
if o.stage=='score':
    f=npread(w/'blind.npz');ids=f['image_ids'].tolist();ci=f['caption_ids'].tolist();req=np.array([ids.index(j) for j in r['requests']]);tgt=np.array([ci.index(c) for c in r['supplied_caption_ids']])
    st=npread(o.semantic/'semantic_state.npz');x,_=document_codes(f['captions'],st['idf'],st['svd']);sim=(x[tgt]@x.T).toarray();sim[np.arange(len(req)),tgt]=-np.inf
    np.savez_compressed(file,sim=sim,req=req,tgt=tgt)
    (w/'tfidf_seal').write_text(sha(file))
else:
    assert sha(file)==(w/'tfidf_seal').read_text()
    d=npread(file);own=npread(w/'labels.npz')['owners'];res={k:[] for k in (1,5,10)}
    for row,i,t in zip(d['sim'],d['req'],d['tgt']):
        good=own==i;good[t]=False;lev=row[good].max();at=row==lev;n=int(at.sum());p=int((good&at).sum());above=int((row>lev).sum())
        for k in res:
            draw=max(0,min(n,k-above));res[k].append(1 if n-p<draw else float(1-np.prod([(n-p-j)/(n-j) for j in range(draw)])))
    dr=np.random.default_rng(20261130).integers(0,len(d['req']),size=(10000,len(d['req'])))
    out={k:{'recall':np.mean(v),'image95':np.quantile(np.array(v)[dr].mean(1),[.025,.975]).tolist()} for k,v in res.items()}
    (H/'text_result.json').write_text(json.dumps(dict(rows=out,rank=sha(file),n=len(d['req'])),indent=2)+'\n')
