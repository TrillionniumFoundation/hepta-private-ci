"""Evaluate the entire frozen family and leave-one-person and TV diagnostics."""
import json
import numpy as np
from balance_study import build,reference,record,VIEWS,require,write,digest
from tie_opt import RULES
from person_tv import stability


def score(cache,root,old,models,frozen,baseline,choices,freeze,out):
    initial=json.loads(frozen.read_bytes())
    prior=json.loads(baseline.read_bytes())
    data=json.loads(freeze.read_bytes())
    ref=reference(root,old)
    require(prior['cache']==digest(cache) and initial['anchor']==digest(old)
            and data['origin']==prior['freeze']==digest(frozen),'binding')
    tables={}
    differences={}
    with np.load(cache,allow_pickle=False) as d:
        p,w,q=d['person'],d['w'],d['q']
        for k in VIEWS:
            name=k+'_open_0'
            t=build(q,w,d,ref,k,'open',0.)
            path=models/(name+'.npy')
            require(digest(path)==initial['files'][name],'primary')
            base=np.load(path,allow_pickle=False)
            for r in ('base',*RULES):
                key=k+'_'+r
                if r=='base':
                    x=base
                else:
                    source=choices/(key+'.npy')
                    require(digest(source)==data['models'][key]['file'],'tie')
                    x=np.load(source,allow_pickle=False)
                row,_=record(p,t,x)
                if r=='base':
                    require(row==prior['models'][name],'exact replay')
                a,b=np.moveaxis(t.map@x,2,0)
                tables[key]=dict(test=row,stability=stability(p,t,x),
                            first_above_micro=int((a.max(1)>1.e-6).sum()),
                            late_above_micro=int((b.max(1)>1.e-6).sum()))
        for k,other in [('phase','phase_direct'),('plain','plain_phase')]:
            differences[k]=int(np.count_nonzero(d[k]!=d[other]))
    write(out,dict(parent=digest(baseline),freeze=digest(freeze),
                   different=differences,models=tables))
