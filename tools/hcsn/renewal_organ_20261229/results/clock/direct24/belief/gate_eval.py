"""Minimal paired replication and finite threshold gate ablation."""
from gate_readout import choose,THRESHOLDS,PIN,checked,two,apply
from gate_develop import open_fields,save,sha,draw,initial,trace,need,m,families
from budget_panel import guarded,stat
from pathlib import Path
import numpy as np
import hashlib
N=524288
CHUNK=4096
SEED=350212264058
def run(out,base,book):
    need(THRESHOLDS==(53/64,39/64,8.,1/8),'frozen constants')
    rng=np.random.default_rng(SEED)
    root=open_fields(base)
    weights=checked(book)
    state,decays=initial()
    stat.LIMIT=720
    digest=hashlib.sha256()
    rec={}
    for law in families:
        buf={}
        routes={}
        min_gap=1.
        for j in range(N//CHUNK):
            x,y=draw(rng,CHUNK,law)
            digest.update(x.tobytes());digest.update(y.tobytes())
            f,e=trace(x,state,decays)
            b=two(np.vstack([x,-x]))
            truth=np.r_[y,-y]
            high=abs(b[:,0]+b[:,1])>THRESHOLDS[0]
            for k,u in [('hcsn',f),('ewma',e)]:
                H=m.features(np.vstack([u,-u]))
                old,new=apply(root,weights,k,H,b)
                picked,g=choose(b,old,new)
                min_gap=min(min_gap,float(abs(g).min()))
                mat=np.column_stack([high,g>0,(~high)&(g>0),picked*old<0])
                routes[k]=routes.get(k,np.zeros(4,'i8'))+mat.sum(0)
                for name,v in [('prior',old),('arbitrated',picked),('only_high',np.where(high,new,old)),('always',new)]:
                    need(np.isfinite(v).all()and (v!=0).all(),'ambiguous')
                    z=((v>0)==(truth>0)).reshape(2,CHUNK).T.copy()
                    buf.setdefault(k+'_'+name,[]).append(z)
        r={k:np.concatenate(v)for k,v in buf.items()}
        tests={};diag={}
        for k in routes:
            a=r[k+'_arbitrated']
            tests[k]=guarded(a,r[k+'_prior'],.05 if law.kind=='static'else -.02)
            for suffix in ('only_high','always'):
                h=k+'_'+suffix
                diag[h]=[int((a&~r[h]).sum()),int((~a&r[h]).sum())]
        rec[law.name]=dict(tests=tests,diag=diag,correct={k:int(v.sum())for k,v in r.items()},
           streams={k:sha(np.packbits(v).tobytes())for k,v in r.items()},
           minimum_gap=min_gap,routes={k:v.tolist()for k,v in routes.items()})
        print(law.name,flush=True)
    save(out,'gate_eval.json',dict(source=sha(Path(__file__).read_bytes()),n=N,seed=SEED,chunk=CHUNK,
        sample=digest.hexdigest(),limit=stat.LIMIT,field=PIN,thresholds=THRESHOLDS,
        results=rec,passed={k:all(r['tests'][k]['all_pass']for r in rec.values())for k in tests}))
