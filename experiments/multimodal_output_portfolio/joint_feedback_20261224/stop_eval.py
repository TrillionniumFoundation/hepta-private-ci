"""Cross-check selected observed histories, isoelastic recursions, and price switches."""
import json
import time
from pathlib import Path
import numpy as np
import torch

from forward_data import Context,records,proposals,gates,signal,make,response,encode
from forward_eval import live
from forward_opt import flags,patterns,MODES,Paid,require,verify_native
from resource_data import weights
from resource_study import paired
from resource_opt import aggregate
from stop_price import BACKBONES,OBJECTIVES,digest,write
import wealth


def inventory():
    for k in BACKBONES:
        for risk in OBJECTIVES:
            for fee in range(16):
                for mode in MODES:
                    yield f'{k}_{risk}_{fee}_{mode}',(k,risk,fee,mode)
    yield from wealth.settings()


def restore(proot,record,wroot,archive):
    policies={}
    summary={}
    for key,(kind,risk,fee,mode) in inventory():
        if type(risk)==int:
            rec=archive['models'][key]
            root=wroot
            chosen=rec['selected']
        else:
            rec=record['models'][kind+'_'+risk]['price'][fee][mode]
            root=proot
            chosen=rec['code']
        path=root/(key+'.npz')
        require(digest(path)==rec['file'],'policy binding')
        with np.load(path,allow_pickle=False) as z:
            require(set(z.files)==set(map(str,patterns(mode))),'patterns')
            policies[key]={int(i):z[i] for i in z.files}
        summary[key]=dict(selected=chosen)
    return policies,dict(models=summary)


def compare(data,train,nets,rules,cached,live_data,tables,frozen):
    people,_,_,s,cue,_,_=data
    w=weights(people)
    q=proposals(data,train,False)
    shock=signal(s,cue)
    states={}
    for kind,((net,body,_),_) in nets.items():
        h=np.stack([v for v,_ in cached[kind]])
        r=np.stack([response(net,body,state,val,kind)
                    for (_,state),val in zip(cached[kind],shock,strict=True)])
        states[kind]=gates(h,r,rules[kind])[:2]
    measures={}
    utility={}
    logs=[]
    worst=error=0.
    for key,(kind,risk,fee,mode) in inventory():
        f,g=states[kind]
        pick=frozen['models'][key]['selected']
        plans=tables[key]
        poly=type(risk)==int
        c={}
        for code,x in plans.items():
            if poly:
                task=wealth.Wealth(q,w,f,g,mode,fee,risk,code)
                row,v=task.check(x,logs)
            else:
                task=Paid(q,w,f,g,mode,fee,risk,code)
                row,v=task.measure(x,logs)
            c[code]=row['ce']
            if code!=pick:
                continue
            u=live_data[key]
            mask=flags(code)[f].astype(bool)
            require(np.array_equal(u[:,0],f) and np.array_equal(u[:,1],np.where(mask,g,-1)),
                    'observed history')
            a,b=np.moveaxis(task.map@x,2,0)
            require(np.array_equal(u[:,2:10],np.column_stack((a,b))),'live allocation')
            err=float(np.max(abs(u[:,10]-v)))
            diff=float(np.max(abs(u[:,11]-v)))
            require(err<1e-11 and diff<4e-7,'loss or quantization')
            error=max(error,err)
            worst=max(worst,diff)
            utility[key]=v
            final=dict(selected=pick,paid=float(w@mask),reads=int(mask.sum()),
                       net=row['ce'],mean=row['mean'],rounded=float(aggregate(u[:,11],w,1.)[0]))
            if poly:
                final.update(wealth=row['wealth'],derivative=row['derivative_error'],
                             tree=row['tree_error'],sensitivity=row['sensitivity'])
            else:
                final.update(reveal=row['reveal_only'],objective=row['value'])
        measures[key]=dict(**final,always=c[3],never=c[0])
    paired_effects={}
    for key,(kind,risk,fee,mode) in inventory():
        if mode!='feedback':
            continue
        name=key[:-9]
        targets={'preset':name+'_preset','single':name+'_single',
                 'exponential':f'{kind}_fixed_{fee}_feedback','plain':f'plain_fixed_{fee}_feedback'}
        paired_effects[name]={k:paired(people,utility[key],utility[j]) for k,j in targets.items()}
    return dict(max_error=error,max_rounding=worst,models=measures,comparisons=paired_effects),logs


@torch.no_grad()
def run(store,bank,model,events,folder,features,joined,original,src,prepared,source,base,exe,build,
        proot,pfile,wroot,wfile,trace,out):
    t=time.perf_counter()
    receipt=json.loads(source.read_bytes())
    prior=json.loads(base.read_bytes())
    price=json.loads(pfile.read_bytes())
    utility=json.loads(wfile.read_bytes())
    require(receipt['events']==digest(events) and receipt['frozen']==digest(original)
            and receipt['gates']==digest(prepared/'gates.json') and
            price['source']==utility['source']==digest(source) and utility['build']==digest(build),
            'conditions')
    require(prior['replay']['labels']==174 and prior['replay']['torch']==str(torch.__version__),
            'first replay')
    tables,frozen=restore(proot,price,wroot,utility)
    rules=json.loads((prepared/'gates.json').read_bytes())
    ctx=Context(store,bank,model,src)
    train=records(events,folder,True)
    data=records(events,folder,False)
    nets=make(ctx,joined,original,encode(features,events,False,data[1]))
    require(ctx.encoder_difference==prior['replay']['evaluation_features'],'numerics')
    mid=time.perf_counter()
    observed,checks,cached=live(data,train,nets,rules,tables,frozen,trace,inventory)
    live_end=time.perf_counter()
    comparison,log=compare(data,train,nets,rules,cached,observed,tables,frozen)
    # Keep the same accounting across the three original prices, verifying the new runs.
    maxdiff=0.
    for key,row in prior['models'].items():
        if key in comparison['models']:
            maxdiff=max(maxdiff,abs(comparison['models'][key]['net']-row['score']['ce']))
    require(maxdiff<1.e-9,'old grids')
    ctx.check()
    report=verify_native(exe,build,log)
    write(out,dict(base=digest(base),prices=digest(pfile),wealth=digest(wfile),native=report,
          execution=checks,trace=digest(trace),max_repeat=maxdiff,
          seconds=dict(setup=mid-t,live=live_end-mid,offline=time.perf_counter()-live_end),
          **comparison))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
