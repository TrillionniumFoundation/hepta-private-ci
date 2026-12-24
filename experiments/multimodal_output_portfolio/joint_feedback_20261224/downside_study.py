"""72 matched fits, native coefficient checks and held-out evaluation."""
import json
from pathlib import Path
import time

import numpy as np
import torch
from downside import Downside,PROFILES,test,verify_native
from resource_data import gram,observed,weights
from resource_study import digest,write,profiles,paired,require,summarize,GROUPS

MODES=('single','preset','feedback','locked')


def tasks(train,data,base,receipt,is_train):
    require(digest(base/'bins.json')==json.loads(receipt.read_bytes())['bins'],'gates')
    states=profiles(data,json.loads((base/'bins.json').read_bytes()))
    q=gram(data,train,is_train)
    w=weights(data[0])
    for k in (0,2,16):
        for kind in GROUPS:
            for scheme in PROFILES:
                for mode in MODES:
                    p=Downside(q,w,*states[kind],'feedback' if mode=='locked' else mode,
                               16,scheme,k/16.)
                    yield f'{k}_{kind}_{scheme}_{mode}',p,mode


def lock(task,x):
    task.lower[:8]=np.tile(x[:4],2)
    task.upper[:8]=task.lower[:8]


def fit(events,folder,base,receipt,exe,build,root,manifest):
    start=time.perf_counter()
    torch.set_num_threads(1)
    root.mkdir(mode=0o700)
    checks=test()
    train=observed(events,folder,True)
    record={}
    log=[]
    for key,p,mode in tasks(train,train,base,receipt,True):
        if mode=='locked':
            lock(p,anchor)
        x,d=p.fit()
        if mode=='single':
            anchor=x.copy()
        s,u=summarize(p,x)
        v,g,*_=p.trace(x,log)
        require(abs(v-d['value'])<1e-11 and abs(g.sum()-1)<1e-11,'objective')
        path=root/(key+'.npy')
        with path.open('xb') as f:
            np.save(f,x,allow_pickle=False)
        record[key]=dict(solver=d,training=s,policy=digest(path))
        if mode=='locked':
            print(key,len(log),max(t['solver']['gap'] for t in record.values()),flush=True)
    audit=verify_native(exe,build,log)
    write(manifest,dict(models=record,native=audit,checks=checks,source=digest(receipt),
                        build=digest(build),elapsed=time.perf_counter()-start))


def score(events,folder,base,receipt,exe,build,root,manifest,out):
    start=time.perf_counter()
    torch.set_num_threads(1)
    d=json.loads(manifest.read_bytes())
    require(d['source']==digest(receipt) and d['build']==digest(build),'inputs')
    arrays={}
    for name,r in d['models'].items():
        path=root/(name+'.npy')
        require(digest(path)==r['policy'],'model')
        arrays[name]=np.load(path,allow_pickle=False)
    train=observed(events,folder,True)
    data=observed(events,folder,False)
    summaries,util={},{}
    log=[]
    for key,p,mode in tasks(train,data,base,receipt,False):
        x=arrays[key]
        if mode=='single':
            anchor=x.copy()
        if mode=='locked':
            lock(p,anchor)
            require(np.array_equal(x[:8],p.lower[:8]),'locked')
        summaries[key],util[key]=summarize(p,x)
        v,g,*_=p.trace(x,log)
        require(abs(v-summaries[key]['risk'])<1e-12 and abs(g.sum()-1)<1e-11,'trace')
    audit=verify_native(exe,build,log)
    comp={}
    for k in (0,2,16):
        for kind in GROUPS:
            def get(prof,mode):
                return util[f'{k}_{kind}_{prof}_{mode}']
            ctr={}
            for scheme in PROFILES:
                for mode in MODES[1:]:
                    ctr[scheme+'_'+mode+'_vs_single']=paired(data[0],get(scheme,mode),get(scheme,'single'))
            for scheme in PROFILES[1:]:
                for mode in MODES:
                    ctr[scheme+'_'+mode+'_vs_constant']=paired(data[0],get(scheme,mode),get('constant',mode))
            comp[f'{k}_{kind}']=ctr
    write(out,dict(frozen=digest(manifest),native=audit,models=summaries,
             comparisons=comp,elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    require(sys.argv[1] in ('fit','score'),'mode')
    (score if sys.argv[1]=='score' else fit)(*(Path(x) for x in sys.argv[2:]))
