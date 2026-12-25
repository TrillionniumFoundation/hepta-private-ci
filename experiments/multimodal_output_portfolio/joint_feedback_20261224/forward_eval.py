"""Reconstruct each funded observation and output before comparing to the offline evaluator."""
import json
import time
from pathlib import Path
import numpy as np
import torch

from forward_data import Context,initial,response,signal,gates,make,records,encode,regression,proposals
from forward_opt import Paid,settings,flags,patterns,CAP,PRICE,verify_native
from resource_opt import C,require,aggregate
from resource_study import digest,write,paired
from resource_data import weights
from debit import reserve,debit,UNIT


def offers(history,train,person):
    center,prior,late=regression(train,person)
    left=[prior[int(history[0].argmax())],*history[1:]]
    return center,left,late


def borrow(visible,t,net,body,state,kind,rule,i,read):
    # The right-hand proposal is unavailable until a purchase has been recorded.
    cue=read()
    shock=signal(tuple(x[None] for x in visible),tuple(x[None] for x in cue))[0]
    r=response(net,body,state,shock,kind)
    j=2*i+int(r@rule['second']>rule['thresholds'][i])
    byte,frame,energy=cue
    return j,[t[byte],frame,np.tile(energy,2),np.stack([frame,frame])]


def decide(kind,mode,x,code,fee,early,compute):
    i=early
    a=x[:4] if mode=='single' else x[4*i:4*i+4]
    remain=CAP-C@a
    require(a.min()>=0 and a.max()<=1 and remain>=-1e-11,'first')
    paid=bool(flags(code)[i])
    first=np.floor(a*UNIT).astype(np.int64).tolist()
    a1,balance=reserve(debit,(0,)*4,first,CAP*UNIT)
    if not paid:
        return a,np.zeros(4),False,None,None,first,[0]*4,balance
    require(remain>=fee-1e-11 and balance>=fee*UNIT,'fund before access')
    balance-=fee*UNIT
    j,right=compute()
    require(j//2==i,'observation')
    offset={'single':4,'preset':8+4*i,'feedback':8+4*j}[mode]
    b=x[offset:offset+4]
    require(len(b)==4 and b.min()>=0 and (a+b).max()<=1+1e-12 and
            C@b<=remain-fee+1e-11,'balance')
    second=np.floor(b*UNIT).astype(np.int64).tolist()
    _,left=reserve(debit,a1,second,balance)
    return a,b,True,j,right,first,second,left


def net_value(center,prior,right,a,b,target,paid,fee):
    q=[]
    for k in range(4):
        c=center[k]
        v=c+a[k]*(prior[k]-c)
        if paid:
            v+=b[k]*(right[k]-c)
        if k==0:
            require(abs(v.sum()-1)<1e-11 and v.min()>=-1e-12,'letter')
        loss=np.square(v-target[k]).sum()/(2. if k==0 else v.size)
        q.append(1.-loss)
    return sum(q)/8+min(q)/2-(PRICE*C@(a+b)+int(paid)*fee)/256.


def frozen(root,report):
    found={}
    for k,(_,_,_,mode) in settings():
        row=report['models'][k]
        p=root/(k+'.npz')
        require(digest(p)==row['file'],'model')
        with np.load(p,allow_pickle=False) as z:
            require(set(z.files)==set(map(str,patterns(mode))),'all stopping rules')
            found[k]={int(j):z[j] for j in z.files}
    return found


def live(data,train,nets,rules,policies,report,trace,inventory=settings):
    people,_,_,s,cue,history,y=data
    result={}
    cached={}
    for kind,((net,body,_),x) in nets.items():
        cached[kind]=[initial(net,body,row,kind) for row in x]
    prepared=[offers(tuple(t[i] for t in history),train,u) for i,u in enumerate(people)]
    records=[]
    checks=dict(first=0,stop=0,buy=0,reads=0,lookups=0,unique_carries=0)
    after={}
    for key,(kind,risk,fee,mode) in inventory():
        pick=report['models'][key]['selected']
        x=policies[key][pick]
        (net,body,_),_=nets[kind]
        rule=rules[kind]
        paths=[]
        for idx,(h,state) in enumerate(cached[kind]):
            center,prior,t=prepared[idx]
            i=int(h@rule['first']>rule['cut'])
            checks['first']+=1
            before=checks['reads']
            def read():
                checks['reads']+=1
                return tuple(t[idx] for t in cue)
            def request():
                checks['lookups']+=1
                if (kind,idx) not in after:
                    visible=tuple(v[idx] for v in s)
                    after[kind,idx]=borrow(visible,t,net,body,state,kind,rule,i,read)
                    checks['unique_carries']+=1
                else:
                    # Independently debit before reusing an identical measured exposure.
                    read()
                return after[kind,idx]
            a,b,paid,j,right,ai,bi,left=decide(kind,mode,x,pick,fee,i,request)
            require(checks['reads']-before==int(paid),'premature read')
            checks['buy' if paid else 'stop']+=1
            records.append([int(paid),fee,*ai,*bi,left])
            target=[row[idx] for row in y]
            v=net_value(center,prior,right,a,b,target,paid,fee)
            vi=net_value(center,prior,right,np.array(ai)/UNIT,np.array(bi)/UNIT,target,paid,fee)
            paths.append([i,-1 if j is None else j,*a,*b,v,vi])
        result[key]=np.asarray(paths)
    with trace.open('xb') as stream:
        np.array(records,dtype='<u4').tofile(stream)
    return result,checks,cached

def offline(data,train,nets,rules,cached,policies,report,observed,exe,build):
    people,_,_,s,cue,_,_=data
    w=weights(people)
    q=proposals(data,train,False)
    states={}
    shock=signal(s,cue)
    for name,((net,body,_),_) in nets.items():
        h=np.stack([x for x,_ in cached[name]])
        r=np.stack([response(net,body,state,delta,name)
                    for (_,state),delta in zip(cached[name],shock,strict=True)])
        states[name]=gates(h,r,rules[name])[:2]
    stats={}
    live_values={}
    audit=[]
    error=rounding=0.
    for key,(kind,risk,fee,mode) in settings():
        f,g=states[kind]
        pick=report['models'][key]['selected']
        line=observed[key]
        opts={}
        for code,x in policies[key].items():
            task=Paid(q,w,f,g,mode,fee,risk,code)
            out,net=task.measure(x,audit)
            if code in (0,pick,3):
                opts[code]=out
            if code!=pick:
                continue
            mask=flags(code)[f].astype(bool)
            require(np.array_equal(f,line[:,0]) and np.array_equal(np.where(mask,g,-1),line[:,1]),
                    'live observation branch')
            a,b=np.moveaxis(task.map@x,2,0)
            require(np.array_equal(np.column_stack([a,b]),line[:,2:10]),'control amounts')
            err=float(abs(net-line[:,10]).max())
            diff=float(abs(line[:,11]-net).max())
            require(err<1e-11 and diff<4e-7,'direct vector vs Gram')
            error=max(error,err)
            rounding=max(rounding,diff)
            live_values[key]=net
        stats[key]=dict(selected=pick,score=opts[pick],always=opts[3]['ce'],never=opts[0]['ce'],
                        grid=float(aggregate(line[:,11],w,1.)[0]))
    contrasts={}
    for key,(kind,risk,fee,mode) in settings():
        if mode!='feedback':
            continue
        prefix=key[:-9]
        top=live_values[key]
        contrast={}
        for label,alt in [('vs_preset',prefix+'_preset'),('vs_single',prefix+'_single'),
                          ('vs_mean',f'{kind}_neutral_{fee}_feedback'),
                          ('vs_plain',f'plain_{risk}_{fee}_feedback')]:
            contrast[label]=paired(people,top,live_values[alt])
        contrasts[prefix]=contrast
    validate=verify_native(exe,build,audit)
    return dict(models=stats,comparisons=contrasts,native=validate,
          occupied={k:np.bincount(g,minlength=4).tolist() for k,(f,g) in states.items()},
          max_error=error,max_rounding=rounding)


@torch.no_grad()
def evaluate(store,bank,model,events,folder,activations,root,receipt,src,prep,ins,exe,build,
             models,manifest,trace,out):
    start=time.perf_counter()
    info=json.loads(ins.read_bytes())
    report=json.loads(manifest.read_bytes())
    require(report['source']==digest(ins) and report['build']==digest(build)
        and digest(prep/'gates.json')==info['gates'] and digest(receipt)==info['frozen']
        and digest(events)==info['events'],'training identity')
    rules=json.loads((prep/'gates.json').read_bytes())
    policies=frozen(models,report)
    ctx=Context(store,bank,model,src)
    train=records(events,folder,True)
    # Bind the recovery path to the original 2.14.1 training partition first.
    require(digest(prep/'training.npz')==info['training'],'training stats')
    pinned=np.load(prep/'training.npz',allow_pickle=False)
    prior=make(ctx,root,receipt,encode(activations,events,True,train[1]))
    training_diff=ctx.encoder_difference
    require(np.array_equal(pinned['person'],train[0]),'training people')
    gram_diff=float(abs(proposals(train,train,True)-pinned['q']).max())
    require(gram_diff<1e-12,'training vectors')
    training_labels=0
    shock=signal(train[3],train[4])
    for kind,((net,body,_),x) in prior.items():
        pairs=[initial(net,body,row,kind) for row in x]
        h=np.stack([item[0] for item in pairs])
        r=np.stack([response(net,body,state,z,kind)
                    for (_,state),z in zip(pairs,shock,strict=True)])
        f,g,_=gates(h,r,rules[kind])
        require(np.array_equal(f,pinned[kind+'_f']) and
            np.array_equal(g,pinned[kind+'_g']),'changed branches')
        training_labels+=2*len(g)
    data=records(events,folder,False)
    rows=encode(activations,events,False,data[1])
    nets=make(ctx,root,receipt,rows)
    mid=time.perf_counter()
    outputs,checks,cache=live(data,train,nets,rules,policies,report,trace)
    end=time.perf_counter()
    comparison=offline(data,train,nets,rules,cache,policies,report,outputs,exe,build)
    ctx.check()
    replay=dict(torch=str(torch.__version__),training_features=training_diff,
        evaluation_features=ctx.encoder_difference,gram=gram_diff,labels=training_labels)
    write(out,dict(replay=replay,frozen=digest(manifest),sources=len(data[0]),people=len(np.unique(data[0])),
          encoding_rows=len(rows),trace=digest(trace),execution=checks,
          seconds=dict(setup=mid-start,live=end-mid,offline=time.perf_counter()-end),**comparison))


if __name__=='__main__':
    import sys
    evaluate(*(Path(x) for x in sys.argv[1:]))
