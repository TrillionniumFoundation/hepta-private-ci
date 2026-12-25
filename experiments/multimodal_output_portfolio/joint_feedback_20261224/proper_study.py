"""Independent post-fit transfer. All plans and input roles are fixed before evaluation."""
import json
import math
import os
from pathlib import Path
import time
import zlib

import numpy as np
import torch
from semantic_fit import ARMS,SEEDS,KINDS,coordinates,panel,seal,get
from semantic_eval import tables,digits,measured,diff,fixed
from proper import policy,score,objective
from window_control import require

NEW={'plan':(True,False),'score':(False,True),'both':(True,True)}
TREATMENTS=(*ARMS,*NEW)


def tune(net,events,x,mode):
    opt=torch.optim.Adam(net.parameters(),lr=.002,foreach=False)
    logs=[]
    for step in range(12):
        opt.zero_grad(set_to_none=True)
        loss,nll=objective(net(x),events,*NEW[mode])
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            net.b0.clamp_(-4,4)
            net.b1.clamp_(-4,4)
            net.u1.clamp_(-1,1)
        if step in (0,11):
            logs.append([loss.item(),nll.item(),norm.item()])
    return logs


def prepare(train,base,prior,source,out,record):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    start=time.perf_counter()
    out.mkdir(mode=0o700)
    _,t=panel(train,'train')
    events=torch.tensor(t.mean(0))
    fit=json.loads(prior.read_bytes())
    original=json.loads(source.read_bytes())
    require(seal(prior)==original['training_sha256'],"starting receipt")
    stats={}
    for k in KINDS:
        for s in SEEDS:
            name=f'{k}_{s}'
            path=base/(name+'_start.pt')
            require(seal(path)==fit['results'][name]['start']['sha256'],"initial")
            for arm in NEW:
                tag=name+'_'+arm
                net,mu,sd=get(path,k)
                x=coordinates(mu,sd)
                logs=tune(net,events,x,arm)
                chk=out/(tag+'.pt')
                with chk.open('xb') as f:
                    torch.save((net.state_dict(),mu,sd),f)
                alt,_,_=get(chk,k)
                with torch.no_grad():
                    z=alt(x)
                    require(torch.equal(z,net(x)),"cold")
                    p=z.double().softmax(-1).reshape(-1,16,16)
                    ce=-score(policy(p,NEW[arm][0]),events,False).sum().log()
                    nll=-(events*p.log()).sum()
                    plans=tables(p.numpy())
                    file=out/(tag+'.npz')
                    with file.open('xb') as f:
                        np.savez_compressed(f,p=p.numpy(),**plans)
                stats[tag]=dict(initial=seal(path),sha=seal(chk),logs=logs,file=seal(file),
                     soft=ce.item(),nll=nll.item(),policies={m:digits(a) for m,a in plans.items()})
            print(name,'sealed',round(time.perf_counter()-start,3),flush=True)
    frozen=dict(steps=216,elapsed=time.perf_counter()-start,baseline=seal(source),extra=stats)
    with record.open('x') as f:
        print(json.dumps(frozen,allow_nan=False,indent=2,sort_keys=True),file=f)


def data(folder,key):
    source=Path(__file__).with_name("proper-inputs.json")
    info=json.loads(source.read_bytes())['groups'][key]
    path=folder/(key+'.z')
    require(seal(path)==info['sha'] and path.stat().st_size==info['bytes'],"input")
    counts=np.frombuffer(zlib.decompress(path.read_bytes()),dtype='<i4').reshape(info['people'],256,16,16)
    n=counts.sum((1,2,3))
    require(int(n.sum())==info['samples'] and n.min()>0 and counts.min()>=0,"samples")
    return counts/n[:,None,None,None]


@torch.no_grad()
def study(t,old,additional,binding,extra):
    raw={}
    records={}
    mean=t.mean(0)
    events=torch.tensor(mean)
    for group,root in ((binding['policies'],old),(extra,additional)):
        for name,provenance in group.items():
            path=root/(name+'.npz')
            require(seal(path)==provenance['file'],"unchanged")
            with np.load(path,allow_pickle=False) as f:
                p=torch.tensor(f['p'])
                h=f['feedback']
            require(digits(h)==provenance['policies']['feedback'],'decision table')
            regular=name.endswith(('_both','_plan'))
            soft=-score(policy(p,regular),events,False).sum().log()
            nll=-(events*p.log()).sum()
            row,raw[name]=measured(h,t)
            records[name]=dict(soft=soft.item(),nll=nll.item(),hard=row['ce'],
                change_only=digits(h)==binding['constants']['all_change'],
                purchase=1-row['purchase_count'][0],all_four=row['all_four'],fee=row['fee'])
    for k,plan in fixed().items():
        require(digits(plan)==binding['constants'][k],"fixed rule")
        m,raw[k]=measured(plan,t)
        records[k]=dict(hard=m['ce'])
    contrasts={}
    means={}
    for k in KINDS:
        for s in SEEDS:
            key=f'{k}_{s}'
            contrasts[key]={}
            for arm in TREATMENTS[:-1]:
                item=diff(raw[key+'_both'],raw[key+'_'+arm])
                contrasts[key][arm]=item
        means[k]={}
        for arm in TREATMENTS:
            g=[records[f'{k}_{s}_{arm}'] for s in SEEDS]
            means[k][arm]={m:float(np.mean([row[m] for row in g])) for m in
                        ('hard','soft','nll','all_four','fee','purchase')}
    return dict(people=len(t),records=records,means=means,paired=contrasts)


def evaluate(folder,old,source,additional,frozen,output):
    start=time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    p=json.loads(frozen.read_bytes())
    require(p['baseline']==seal(source),"input")
    binding=json.loads(source.read_bytes())
    result={k:study(data(folder,k),old,additional,binding,p['extra']) for k in ('additional','original')}
    result.update(frozen_sha=seal(frozen),elapsed=time.perf_counter()-start)
    with output.open('x') as f:
        print(json.dumps(result,allow_nan=False,indent=2,sort_keys=True),file=f)


if __name__=='__main__':
    import sys
    fn={'prepare':prepare,'evaluate':evaluate}[sys.argv[1]]
    fn(*(Path(x) for x in sys.argv[2:]))
