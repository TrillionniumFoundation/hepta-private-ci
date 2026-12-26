"""Transfer frozen continuous controls and compare actual causal and counterfactual policies."""
import json
import time
import numpy as np
import torch
from endo_control import cases,Controller,STEPS,reward
from endo_data import sample,account,verify,compare,digest,write,require
from downside import verify_native
from debit import reserve,debit,UNIT
from resource_study import paired

MAIN='phase_forward_balanced_action'


def integers(v):
    return [int(x) for x in torch.floor(v[0]*UNIT).long()]


@torch.no_grad()
def individual(net,obs,action,trace):
    x,geometry,shock=obs
    first=[]
    last=[]
    for i in range(len(x)):
        h,a=net.begin(x[i:i+1])
        ai=integers(a)
        booked=reserve(debit,(0,)*4,ai,15*UNIT)
        require(booked is not None,'fund first')
        b,_,_=net.finish(h,a,geometry[i:i+1],shock[i:i+1],action)
        bi=integers(b)
        done=reserve(debit,booked[0],bi,booked[1])
        require(done is not None,'fund late')
        trace.append([1,1,*ai,*bi,done[1]])
        first.append(a)
        last.append(b)
    return torch.cat(first),torch.cat(last)


def test(args,src,frozen,inputs,root,old,path,prior,exe,build,models,freeze,trace,out):
    start=time.perf_counter()
    trained=json.loads(freeze.read_bytes())
    check=json.loads(prior.read_bytes())
    require(trained['frozen']==digest(frozen) and trained['inputs']==digest(inputs)
            and trained['anchor']==digest(old) and trained['build']==digest(build)
            and check['cache']==digest(path),'binding')
    ctx,bundle,ref,p,obs,target=sample(args,src,frozen,prior,root,old,path,False)
    a0,b0=target.ref[:4].expand(len(p),4),target.ref[4:].expand(len(p),4)
    q0,u0=reward(target.q,a0,b0)
    w=target.w
    net0=u0.numpy()
    ce0=float(target.combine(u0,'fixed'))
    comparator=check['models']['phase_open_0']
    require(abs(ce0-comparator['reference'][-1])<1.e-11,'base')
    log=[]
    table={}
    paths=[]
    utility={}
    worst=np.zeros(3)
    causal=np.zeros(3)
    for name,(body,risk,objective,source) in cases():
        act=source=='action'
        net=Controller(bundle,ref,body)
        history={}
        for step in STEPS:
            item=models/f'{name}_{step}.pt'
            require(digest(item)==trained['models'][name]['history'][str(step)]['file'],'state')
            net.load_state_dict(torch.load(item,weights_only=True,map_location='cpu'),strict=True)
            with torch.no_grad():
                first,last,h,r,u=net(*obs,act)
                a,b=individual(net,obs,act,paths)
                cap=account(a,b)
                val,q,y,dst,im=target.score(a,b,risk,objective)
                alt=net.finish(h,first,obs[1],obs[2],not act)[0]
                account(first,alt)
                other=reward(target.q,first,alt)[1]
                ca,cb=(torch.floor(t*UNIT)/UNIT for t in (a,b))
                quant=reward(target.q,ca,cb)[1]
                causal=np.maximum(causal,[float((a-first).abs().max()),
                        float((b-last).abs().max()),float((quant-y).abs().max())])
                ce=float(target.combine(y,'fixed'))
                downside=float(target.combine(y,'forward'))
                quality=w@q
                pair=paired(p,y.numpy(),net0)
                require(abs(pair['delta']-ce+ce0)<1.e-11,'agreement')
                utility[name,step]=y.numpy()
                record=dict(ce=ce,downside=downside,quality=quality.tolist(),
                   difference=(quality-w@q0).tolist(),objective=float(val),relative=im.tolist(),
                   peak=float(cap.max()),mean_use=float(w.numpy()@cap),a=(w@a).tolist(),
                   b=(w@b).tolist(),diagnostics=verify(net,obs,act),
                   vs_anchor=pair,vs_balanced=ce-comparator['ce'],
                   vs_toggled=paired(p,y.numpy(),other.numpy()),
                   grid=float(target.combine(quant,'fixed')))
            if net.kind=='phase' and step==STEPS[-1]:
                record['independent']=compare(net,obs,act,len(p))
            worst=np.maximum(worst,target.audit(y,log))
            history[step]=record
        table[name]=history
        print(name,round(history[STEPS[-1]]['ce'],9),flush=True)
    ctx.check()
    require((causal<np.array([1e-11,1e-11,1e-6])).all(),'agreement')
    pairs={}
    for name,_ in cases():
        pairs[name]={t:paired(p,utility[MAIN,t],utility[name,t]) for t in STEPS}
    with trace.open('xb') as f:
        np.array(paths,dtype='<u4').tofile(f)
    native=verify_native(exe,build,log)
    write(out,dict(freeze=digest(freeze),prior=digest(prior),trace=digest(trace),
            execution=dict(first=len(paths),buy=len(paths),stop=0),
            native=native,causal=causal.tolist(),check=worst.tolist(),anchor=ce0,primary=MAIN,
            comparisons=pairs,models=table,elapsed=time.perf_counter()-start))
