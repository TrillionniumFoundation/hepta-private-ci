"""Read the balance freeze, keep training-only constraints, and seal all optima."""
import time
import json
import numpy as np
from balance_study import reference,build,digest,write,record,VIEWS
from tie_opt import Ties,RULES,require


def train(prepared,receipt,root,old,models,freeze,dest,report):
    started=time.perf_counter()
    data=json.loads(freeze.read_bytes())
    src=json.loads(receipt.read_bytes())
    require(data['source']==digest(receipt) and data['anchor']==digest(old)
        and digest(prepared/'training.npz')==src['training'],'source')
    ref=reference(root,old)
    dest.mkdir(mode=0o700)
    rows,limits={},{}
    with np.load(prepared/'training.npz',allow_pickle=False) as d:
        p,q,w=d['person'],d['q'],d['w']
        for k in VIEWS:
            name=k+'_open_0'
            path=models/(name+'.npy')
            require(digest(path)==data['files'][name],'primary weights')
            primary=np.load(path,allow_pickle=False)
            for rule in RULES:
                t=build(q,w,d,ref,k,'open',0.)
                sub=Ties(t,p,primary,rule)
                limits[k]=sub.info
                x,r=sub.fit()
                summary,_=record(p,t,x)
                key=k+'_'+rule
                target=dest/(key+'.npy')
                with target.open('xb') as f:
                    np.save(f,x,allow_pickle=False)
                rows[key]=dict(file=digest(target),solver=r,training=summary)
                print(key,r,flush=True)
        checks={k:int(np.count_nonzero(d[k]!=d[other])) for k,other in
                 [('phase','phase_direct'),('plain','plain_phase')]}
    write(report,dict(origin=digest(freeze),models=rows,limits=limits,different=checks,
                      elapsed=time.perf_counter()-started))
