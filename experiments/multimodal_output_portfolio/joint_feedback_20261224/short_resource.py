"""Transfer frozen policies without estimating a new conditional outcome law."""
import json
from pathlib import Path
import time
import numpy as np
import torch

from resource_opt import Problem,require
from resource_data import observed,weights,gram
from resource_study import digest,write,profiles,paired,summarize,GROUPS
from resource_lock import proposal_state
from downside import PROFILES


def load(root,receipt,kind):
    item=json.loads(receipt.read_bytes())
    field='policy' if kind=='downside' else 'file'
    records=item['models' if kind=='downside' else 'weights']
    arrays={}
    for k,r in records.items():
        path=root/(k+'.npy')
        require(digest(path)==r[field],'frozen policy')
        arrays[k]=np.load(path,allow_pickle=False)
    return item,arrays


def measure(data,train,bins,cut,locked,downside,same):
    person=data[0]
    q=gram(data,train,same)
    w=weights(person)
    idx=profiles(data,bins)
    s=(proposal_state(q)@cut['coef']>cut['cut']).astype(int)
    result={}
    for tag,models in [('lock',locked),('downside',downside)]:
        summaries={}
        net={}
        contrasts={}
        for name,x in models.items():
            if tag=='lock':
                cap,k,kind,role=name.split('_',3)
                cap=int(cap)
                mode='preset' if role=='late_preset' else 'feedback'
            else:
                k,kind,scheme,role=name.split('_')
                cap=16
                mode='feedback' if role=='locked' else role
            first,last=idx[kind]
            if role=='proposal':
                last=2*first+s
            task=Problem(q,w,first,last,mode,cap,'fixed',int(k)/16.)
            summaries[name],net[name]=summarize(task,x)
        if tag=='lock':
            for k in net:
                prefix,role=k.rsplit('_',1)
                if role=='base':
                    contrasts[prefix]={a:paired(person,net[prefix+'_'+a],net[k])
                        for a in ('late','late_preset','both','limited','early','proposal')}
        else:
            for k in (0,2,16):
                for kind in GROUPS:
                    key=f'{k}_{kind}'
                    contrasts[key]={a:paired(person,net[f'{key}_{a}_locked'],net[f'{key}_{a}_single'])
                        for a in PROFILES}
                    contrasts[key]['preference']=paired(person,net[key+'_forward_locked'],
                                                              net[key+'_constant_locked'])
        result[tag]=dict(models=summaries,contrasts=contrasts)
    return dict(n=len(person),people=len(np.unique(person)),
                occupied={k:int(len(np.unique(b))) for k,(a,b) in idx.items()},**result)


def study(events,folder,short,shortfolder,base,receipt,root,lfile,zroot,zfile,out):
    torch.set_num_threads(1)
    start=time.perf_counter()
    require(digest(base/'bins.json')==json.loads(receipt.read_bytes())['bins'],'gate')
    bins=json.loads((base/'bins.json').read_bytes())
    l,locked=load(root,lfile,'lock')
    z,downside=load(zroot,zfile,'downside')
    require(l['gate']==digest(root/'filter.json') and z['source']==digest(receipt),'gate')
    cut=json.loads((root/'filter.json').read_bytes())
    train=observed(events,folder,True)
    summary={}
    for name,same in [('evaluation',False),('auxiliary',True)]:
        data=observed(short,shortfolder,same,True)
        summary[name]=measure(data,train,bins,cut,locked,downside,same)
    write(out,dict(lock=digest(lfile),downside=digest(zfile),base=digest(receipt),
                   selection=digest(short),elapsed=time.perf_counter()-start,**summary))


if __name__=='__main__':
    import sys
    study(*(Path(x) for x in sys.argv[1:]))
