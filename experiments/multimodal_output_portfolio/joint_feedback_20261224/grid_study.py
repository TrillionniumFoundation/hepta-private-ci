"""Quantize frozen portfolio weights without opening the held-out events."""
import json
from pathlib import Path
import time

import numpy as np
import torch
from short_resource import load
from resource_grid import METHODS,compile_table,packets,require
from resource_opt import Problem
from resource_lock import proposal_state
from resource_study import digest,write,profiles,summarize
from resource_data import weights,observed,gram

BITS=(4,8,12,16,24)
MAIN=('lock/16_16_phase_base','lock/16_16_phase_late')


def cases(root,lfile,zroot,zfile):
    l,locked=load(root,lfile,'lock')
    z,zset=load(zroot,zfile,'downside')
    require(len(locked)==126 and len(zset)==72,'cases')
    models={}
    for label,block in [('lock',locked),('downside',zset)]:
        for key,x in block.items():
            if label=='lock':
                cap,k,kind,role=key.split('_',3)
                cap=int(cap)
                mode='preset' if role=='late_preset' else 'feedback'
            else:
                k,kind,scheme,role=key.split('_')
                cap=16
                mode='feedback' if role=='locked' else role
            models[label+'/'+key]=(cap,int(k)/16.,kind,role,mode,x)
    return models


def compile_all(models,trace):
    tables={}
    stats={}
    rows=[]
    for bits in BITS:
        tables[bits]={}
        nearest=branches=0
        limits={m:[] for m in METHODS}
        for key,(cap,price,kind,role,mode,x) in models.items():
            out,lim,bad=compile_table(x,cap,price,bits)
            nearest+=bad
            branches+=len(packets(out['floor'],cap))
            for m,z in out.items():
                limits[m].append(lim[m])
                if bits==24:
                    rows.extend(packets(z,cap))
            tables[bits][key]=(out,lim)
        for m in ('floor','late'):
            a,b=[tables[bits][key][0][m][:8] for key in MAIN]
            require(np.array_equal(a,b),'same first choice')
        stats[bits]=dict(branches=branches,nearest_over=nearest,models=len(models),
            methods={m:dict(bound=float(np.max(v)),mean_bound=float(np.mean(v))) for m,v in limits.items()})
    with trace.open('xb') as f:
        np.array(rows,dtype='<u4').tofile(f)
    return tables,stats,len(rows)


def score(models,tables,train,data,bins,cut):
    q=gram(data,train,False)
    w=weights(data[0])
    states=profiles(data,bins)
    signal=(proposal_state(q)@cut['coef']>cut['cut']).astype(int)
    baseline={}
    gap={b:{m:[] for m in METHODS} for b in BITS}
    for key,(cap,price,kind,role,mode,x) in models.items():
        first,last=states[kind]
        if role=='proposal':
            last=2*first+signal
        p=Problem(q,w,first,last,mode,cap,'fixed',price)
        original,orig=summarize(p,x)
        baseline[key]=original['ce']
        for bits,block in tables.items():
            out,lim=block[key]
            for m,y in out.items():
                s,u=summarize(p,y/(1<<bits))
                change=s['ce']-baseline[key]
                distance=float(np.max(np.abs(u-orig)))
                require(abs(change)<=distance+1e-14 and distance<=lim[m]+1e-14,'bound')
                gap[bits][m].append((change,distance))
    a,b=MAIN
    diff=baseline[b]-baseline[a]
    details={}
    ids=[list(models).index(k) for k in MAIN]
    for bits,slots in gap.items():
        line={}
        for m,r in slots.items():
            v,d=np.array(r).T
            line[m]=dict(mean_abs=float(np.mean(abs(v))),max_abs=float(np.max(abs(v))),
                         max_path=float(d.max()),contrast=float(diff+v[ids[1]]-v[ids[0]]))
        details[bits]=line
    return dict(n=len(data[0]),people=len(np.unique(data[0])),contrast=diff,grid=details)


def study(events,folder,short,shortfolder,base,receipt,root,lfile,zroot,zfile,trace,out):
    torch.set_num_threads(1)
    start=time.perf_counter()
    require(digest(base/'bins.json')==json.loads(receipt.read_bytes())['bins'],'gate')
    require(digest(root/'filter.json')==json.loads(lfile.read_bytes())['gate'],'proposal')
    require(json.loads(zfile.read_bytes())['source']==digest(receipt),'source')
    models=cases(root,lfile,zroot,zfile)
    tables,stats,n=compile_all(models,trace)
    compiled=time.perf_counter()-start
    bins=json.loads((base/'bins.json').read_bytes())
    cut=json.loads((root/'filter.json').read_bytes())
    train=observed(events,folder,True)
    measures={}
    for key,a,b,is_short in [('original',events,folder,False),('short',short,shortfolder,True)]:
        measures[key]=score(models,tables,train,observed(a,b,False,is_short),bins,cut)
    write(out,dict(lock=digest(lfile),downside=digest(zfile),base=digest(receipt),
                   packet_rows=n,fixture=digest(trace),compilation=compiled,statistics=stats,
                   elapsed=time.perf_counter()-start,**measures))


if __name__=='__main__':
    import sys
    study(*(Path(x) for x in sys.argv[1:]))
