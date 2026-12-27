"""Train on the original 15 participants only. Seal prior and hard policy per run."""
import os
import math
import time
import json
from pathlib import Path
import numpy as np
import torch
from action_fit import configure,write
from semantic_fit import get,coordinates,panel,seal,SEEDS,KINDS
from semantic_eval import digits,baselines
from sequence_risk import ARMS,STATIC,Tree,test
from risk_curve import SCHEDULES
from window_control import require


def train(kind,source,expected,mode,path,d):
    require(seal(source)==expected,'initial network')
    start=time.perf_counter()
    net,mu,sd=get(source,kind)
    x=coordinates(mu,sd)
    eta,alpha=ARMS[mode]
    opt=torch.optim.Adam(net.parameters(),lr=.002,foreach=False)
    tree=Tree(eta)
    logs=[]
    for step in range(12):
        opt.zero_grad(set_to_none=True)
        value,nll=tree.objective(net(x),d,alpha)
        value.backward()
        norm=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            net.u1.clamp_(-1,1)
            net.b0.clamp_(-4,4)
            net.b1.clamp_(-4,4)
        if step in (0,11):
            logs.append([float(value.detach()),float(nll.detach()),float(norm)])
    with path.open('xb') as f:
        torch.save((net.state_dict(),mu,sd),f)
    other,_,_=get(path,kind)
    with torch.no_grad():
        require(torch.equal(other(x),net(x)),'cold fit')
        p=other(x).double().softmax(-1).reshape(-1,16,16)
    return p,dict(logs=logs,initial=expected,weight=seal(path),alpha=alpha,seconds=time.perf_counter()-start)


@torch.no_grad()
def freeze(out,name,p):
    table={}
    identity={}
    for k,eta in SCHEDULES.items():
        action,_=Tree(eta,math.inf).hard(p)
        table[k]=action
        identity[k]=digits(action)
    path=out/(name+'.npz')
    with path.open('xb') as f:
        np.savez_compressed(f,p=p.numpy(),**table)
    return dict(file=seal(path),decisions=identity)


def prepare(source,base,old,old_seal,out,receipt):
    configure()
    checks=test()
    start=time.perf_counter()
    n,m=panel(source,'train')
    x=torch.tensor(m.mean(0))
    fit=json.loads(old.read_bytes())
    require(seal(old)==json.loads(old_seal.read_bytes())['training_sha256'],'initial seal')
    out.mkdir(mode=0o700)
    record={}
    baseline=torch.tensor(baselines(n,m.mean(0))['hierarchy'])
    record['hierarchy']=freeze(out,'hierarchy',baseline)
    for seed in SEEDS:
        for kind in KINDS:
            key=f'{kind}_{seed}'
            names=fit['results'][key]
            init=base/(key+'_start.pt')
            for arm in ARMS:
                name=key+'_'+arm
                p,stats=train(kind,init,names['start']['sha256'],arm,out/(name+'.pt'),x)
                record[name]=dict(**freeze(out,name,p),**stats)
            name=key+'_likelihood'
            reference=base/(name+'.pt')
            require(seal(reference)==names['likelihood']['sha256'],'likelihood')
            net,mu,sd=get(reference,kind)
            with torch.no_grad():
                p=net(coordinates(mu,sd)).double().softmax(-1).reshape(-1,16,16)
                record[name]=dict(**freeze(out,name,p),weight=seal(reference))
            print(key,len(record),round(time.perf_counter()-start,2),flush=True)
    write(receipt,dict(checks=checks,models=record,n=n,training=seal(source),
          start=seal(old),steps=len(ARMS)*len(KINDS)*len(SEEDS)*12,elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    prepare(*(Path(x) for x in sys.argv[1:]))
