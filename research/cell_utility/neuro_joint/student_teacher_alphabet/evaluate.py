"""Window outcomes after synchronization, paired with the same devices and arrivals."""
from fractions import Fraction as Q
from hashlib import sha256
from math import ceil
import json
from pathlib import Path
import sys

from . import train as f

t,g,l,x,np,m,u,check,e=f.t,f.g,f.l,f.x,f.np,f.m,f.u,f.check,f.f.e
BATCHES=t.tree.BATCHES


def delayed(first,batch):
    n=len(first)
    check(n%batch==0 and batch in BATCHES and first.shape==(n,m.P))
    check(((first==0)|((first>m.B)&(first<m.N))).all())
    waiting=batch-1-np.arange(n,dtype=np.int64)%batch
    available=m.B+waiting[:,None]
    actual=np.where(first>0,np.maximum(first,available),0)
    lost=actual-first
    check(actual.max()<m.N and lost.min()>=0 and lost.max()<batch)
    check(np.array_equal(first>0,actual>0))
    return actual,dict(wait_max=int(waiting.max()),wait_average=str(Q(int(waiting.sum()),n)),
                       delayed=int((lost>0).sum()),opportunities_lost=int(lost.sum()),
                       maximum_lost=int(lost.max()),first_sum=int(actual.sum()),
                       first_min=int(actual[actual>0].min()) if actual.any() else None)


def cost(category,d,batch,history,network,exchange,benefit):
    key=str(d)
    bill=network["measured"][key]["batches"][str(batch)]
    profile=exchange[key]
    elapsed=profile["batches"][str(batch)]
    timings=history[category]["phases"]
    n=sum(g.PANEL.values())
    check(t.tree.ledger(n,d,batch)==bill)
    tree=Q(elapsed["cpu"]+elapsed["children"],10**9*n*m.P)
    tags=Q(profile["encode"]["cpu"],10**9*n*m.P)
    select=Q(timings[key]["cpu"]-timings["local"]["cpu"],10**9*g.PANEL[category]*m.P)
    extra=tags+tree+select
    wire=Q(bill["sends"],m.P)
    size=10*96*l.comb(47+d-1,d-1)
    return dict(wire=str(wire),extra_cpu=str(extra),encoding_cpu=str(tags),exchange_cpu=str(tree),
                choice_delta_cpu=str(select),model_bytes=size,wire_amortization_vs_94=ceil(size/(94-wire)),
                byte_at_zero_cpu=str(benefit/wire),cpu_at_zero_wire=str(benefit/extra) if extra>0 else None)


def paired(current,starts,others,limit):
    return {name:e.difference(current,score,limit,None,(starts,positions))
            for name,(score,positions) in others.items()}


def group(name,category,offset,rows,full,gains,history,network,exchange):
    n=len(rows)
    check(rows.shape==(n,m.P,4,2) and full.shape==(n,m.P))
    check((rows[:,:,:,1]<=m.K).all() and ((rows[:,:,:,1]>0)|(rows[:,:,:,0]==0)).all())
    first=rows[:,:,:,0]
    local,control=e.evaluate(gains,first[:,:,3])
    peer,all_stats=e.evaluate(gains,full)
    bit,baseline=e.evaluate(gains,first[:,:,0])
    limit=e.REMAINING*int(np.abs(e.gain_table()).max())
    report={}
    for j,d in enumerate((2,3,4)):
        methods={}
        direct=first[:,:,j]
        instant,original=e.evaluate(gains,direct)
        for batch in BATCHES:
            starts,delay=delayed(direct,batch)
            utility,stats=e.evaluate(gains,starts)
            check(original["opportunities"]-stats["opportunities"]==delay["opportunities_lost"])
            check(original["errors"]==stats["errors"] and stats["triggered"]==original["triggered"])
            other=dict(local=(local,first[:,:,3]),full=(peer,full),bit=(bit,first[:,:,0]))
            if batch>1:
                other["same_immediate"]=(instant,direct)
                bit_time,_=delayed(first[:,:,0],batch)
                other["same_batch_bit"]=(e.evaluate(gains,bit_time)[0],bit_time)
            pairs=paired(utility,starts,other,limit)
            price=cost(category,d,batch,history,network,exchange,Q(pairs["local"]["delta"]))
            methods[batch]=dict(stats=stats,pairs=pairs,waiting=delay,price=price)
        report[d]=dict(methods=methods,changed_from_local=int((rows[:,:,j,1]!=rows[:,:,3,1]).sum()))
    return dict(used_to_fit=name=="train",offset=offset,panels=n,devices=n*m.P,
                local=control,full=all_stats,bit=baseline,alphabets=report)


def run(source,stream):
    raw=(f.HERE/"selection.json").read_bytes()
    clock=(f.HERE/"runtime.json").read_bytes()
    wire=(f.HERE/"transport_runtime.json").read_bytes()
    selection,history,exchange=map(json.loads,(raw,clock,wire))
    network=json.loads((f.HERE/"transport.json").read_bytes())
    check(network["files"]==t.identity() and selection["files"]==f.identity())
    chosen,fit,_,previous,seed=t.sources()
    check(selection["seed"]==previous["seed"] and list(map(tuple,selection["chosen"]))==chosen)
    locations={}
    aggregate=sha256()
    for key,n in g.PANEL.items():
        control=f.f.bit.decode(source,n,previous["conditions"][key])
        portion=stream.read(n*m.P*4*4)
        check(x.digest(portion)==selection["conditions"][key]["choices"])
        aggregate.update(portion)
        entries=np.frombuffer(portion,dtype="<u2").reshape(n,m.P,4,2).astype(np.int64)
        peer=control[:,:,u.METHODS.index(u.PEER)].astype(np.int64)
        locations[key]=(entries,peer)
    check(source.read(1)==stream.read(1)==b"" and aggregate.hexdigest()==selection["choices"])
    scores=e.gain_table()
    results={}
    for name,category,left,right,offset in t.slices():
        people=np.stack([g.profiles(seed,category,j) for j in range(left,right)])
        rows,full=locations[category]
        data=group(name,category,offset,rows[left:right],full[left:right],scores[people],history,network,exchange)
        if name=="train":
            check(data["local"]["within"]==fit["own"] and data["bit"]["within"]==fit["binary"]["within"])
            for d,stage in enumerate(fit["stages"],3):
                best=next(v for v in stage["candidates"].values() if v["model"]["cuts"]==stage["winner"])
                check(data["alphabets"][d]["methods"][1]["stats"]["within"]==best["within"])
        results[name]=data
    check((f.HERE/"selection.json").read_bytes()==raw and f.identity()==selection["files"])
    return dict(selection=x.digest(raw),runtime=x.digest(clock),network_runtime=x.digest(wire),
                classes=results)


if __name__=="__main__":
    with Path(sys.argv[1]).open("rb") as previous,Path(sys.argv[2]).open("rb") as updated:
        print(json.dumps(run(previous,updated),indent=2,sort_keys=True))
