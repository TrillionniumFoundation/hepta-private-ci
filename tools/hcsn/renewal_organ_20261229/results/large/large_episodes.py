"""Label-free inference on token IDs. Commands are not distributed with this program."""
from pathlib import Path
import hashlib,json,numpy as np
from large_lanes import (sm,step,inputs,audit,head,matrix,COUNT,ROWS,materialize,overwrite,specialize,
                         changes,restore,signals,digest,diff_state,aggregate,sha,save,check)
EVENT='b5ee66d33e3da19d9c981b5045ac2feed9a0bf15a6b33517710bd073004219fc'
ROOTS={"0.1B":["555b9ec5fa3ad17c0d6fcc0c7a8ef01719c175d59a1b79d4e7b6c6fea806fcd4","95fc5aabdcdef11eccb7d4bc2451c639d87a14e7f9b6ae86e03e380bfe4a06ac","86d68b3ab37c812ddc919c4f7a4c77e4f15ddc1dd55a0f23456ed0a063bd5163"],"0.5B":["a3b1e3b86547ebfbe417e921522842e47ac06f942f1206efe7f29cbef8a7802b","99066d8c8956c582185678547a35f8a1a750192257d8d57ffd7e1182362fa750","4ac832e5fa43a2e394aca52a8e3988d59650e071e2c6e309518263f5b980cb17"],"1B":["3c0da5d762ab6199026360258c5f173f7cc8b52f90f1106974223f5be603b2b3","510fb1126734efa06dd5f7c0678d4f381b64a7c1b93d3f9e7e82c340454d20ec","6699f3e717edd3d77904eb981400f3d7b915df9057a2b6ce6862f5f21b1525dc"]}
def events(path):
    b=path.read_bytes()
    check(sha(b)==EVENT,'event identity')
    r=[tuple(json.loads(row))for row in b.splitlines()]
    check(len(r)==len(set(r))==20910 and sum(map(len,r))==172598,'format')
    check(all(1<=len(x)<=10 and x[-1]==0 and all(type(i)is int and 1<=i<=13 for i in x[:-1])for x in r),'IDs')
    return r
def packet(q):
    check(q.shape==(16,)and np.isfinite(q).all() and not np.any(q==0),'signal')
    return int((q>0)@(1<<np.arange(15,-1,-1)))
def encode_output(sequences):
    return (json.dumps(sequences,separators=(',',':'),allow_nan=False)+'\n').encode()
def secret(d,name,b):
    with (d/name).open('xb')as file:
        check(file.write(b)==len(b),'output short')
    return sha(b)
def replay_reset(matrix_file,path,d,size):
    data=matrix_file.read_bytes()
    check(sha(data)==ROOTS[size][2],'numerical map')
    f=np.load(matrix_file,allow_pickle=False)
    check(f.shape==(COUNT,len(ROWS)) and np.isfinite(f).all()and not np.any(f==0),'format')
    xs=events(path)
    calls=0
    def callback(ids):
        nonlocal calls
        calls+=len(ids)
        return f[ids]
    seq=sm.streams(xs,callback)
    check(calls==172598 and seq==sm.batch(xs,f),'feedback')
    response=secret(d,'reset_predictions.json',encode_output(seq))
    occupancy=np.zeros(COUNT,'i8')
    for x in xs:
        trail=[];sm.run(x,table=f,trace=trail)
        np.add.at(occupancy,trail,1)
    record=dict(size=size,n=len(seq),event_sha256=EVENT,numeric=sha(data),calls=calls,addresses=int((occupancy>0).sum()),
                occupancy=digest(occupancy),decisions=response,refused=seq.count(None))
    save(d,'reset.json',record)
def trial(p,w,xs,order):
    """At every event use dense layers and continuous state. Retire a row only after EOS."""
    n=len(order)
    jobs=[xs[i]for i in order];y=[[]for _ in jobs]
    state=None;control=np.zeros(n,'i8')
    calls=0;min_bit=float('inf');gap=float('inf');low=-float('inf');high=float('inf');hops=[]
    for tick in range(max(map(len,jobs))):
        active=np.array([i for i,x in enumerate(jobs)if tick<len(x)])
        if state is not None:
            b,a,m,t=state
            keep=np.searchsorted(prev,active)
            check(np.array_equal(prev[keep],active),'active set')
            state=b[:,keep,:],a[:,keep,:],m[keep],t
        q=np.array([jobs[i][tick]for i in active])
        ids=16*control[active]+q
        hidden,state,proof=step(p.config,w,inputs(ids),state,True)
        v=audit(ids,proof,state[0])
        gap=min(gap,v['gap_min']);low=max(low,v['match_max']);high=min(high,v['others_min'])
        z=head(w,hidden)[:,ROWS]
        check(np.isfinite(z).all() and not np.any(z==0),'output')
        min_bit=min(min_bit,float(abs(z).min()))
        for i,r in zip(active,z):
            tokens=sm.decode(r)
            check(tokens is not None,'output')
            y[i].append(tokens);control[i]=tokens[0]
        calls+=len(ids);prev=active
        hops.append([tick,len(ids),digest(ids),digest(z),*[digest(s)for s in state[:3]]])
    seq=[sm.dispatch(r)for r in y]
    return seq,dict(ticks=hops,events=calls,min_abs=min_bit,gap=gap,largest_active=low,smallest_inactive=high)
def child(size):
    p,w,base=materialize(size)
    origin=diff_state(w)
    check(aggregate(origin)==ROOTS[size][0],'parent')
    undo=overwrite(p,w)
    specialize(p,w,signals())
    check(aggregate(diff_state(w))==ROOTS[size][1],'version')
    return p,w,base,undo
def package(p,w,size,d):
    W,b=matrix(w)
    name='child_'+size+'.npz'
    with (d/name).open('xb')as out:
        np.savez(out,readout=W[list(ROWS)].astype('<f4'),bias=b[list(ROWS)].astype('<f4'),
              rows=np.array(ROWS,'i4'),addresses=inputs(np.arange(COUNT))[:,:9].astype('i1'),
              amplitude=np.array([2048.,1024.],'<f4'),table=signals(),id=np.array(ROOTS[size],dtype='S64'))
    raw=(d/name).read_bytes()
    print(name,sha(raw),flush=True)
    return dict(file=name,bytes=len(raw),sha256=sha(raw))
def pilot(path,d,size):
    p,w,base,undo=child(size)
    model=package(p,w,size,d)
    xs=events(path)
    order=np.random.Generator(np.random.PCG64(347519072893)).choice(len(xs),size=128,replace=False)
    y,s=trial(p,w,xs,order)
    check(s['min_abs']>.05,'margin')
    predictions=secret(d,'pilot_predictions.json',encode_output(y))
    restore(w,undo)
    check(aggregate(diff_state(w))==ROOTS[size][0],'undo')
    save(d,'pilot.json',dict(size=size,events_sha=EVENT,chosen=digest(order.astype('<i8')),n=len(y),
         predictions=predictions,refused=y.count(None),steps=s,package=model,restored=True))
