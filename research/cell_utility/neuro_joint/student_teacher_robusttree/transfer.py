"""Use the locked first-source policies on subsequent recipient sources, via live processes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

from . import full as x

t,b,w,d,check=x.t,x.b,x.w,x.d,x.check
prior=t.prior
clock=prior.clock


def replay(active,slots,expected):
    billed=[]
    incoming=[]
    for i,event in enumerate(prior.schedule(),start=1):
        src,k,donor=event
        if src==0:
            continue
        owner=0 if k==w.VOID else slots[k]
        values=active.read(i,event,owner)
        if not owner:
            base=values
        else:
            billed.append((owner,t.live.fee(values)))
            values=w.add(base,values)
        _,_,payload=prior.unpack(values)
        digest=sha256(payload).hexdigest()
        check(digest==expected[i-1])
        incoming.append(digest)
    check(len(incoming)==434 and len(billed)==432)
    return billed,t.root(incoming)


def visit(blocks,slots,expected,table,batch):
    check(table[0]==table[-1]==d.ORIGINAL)
    start=clock.now()
    active=t.live.l.Live(blocks)
    timing=dict(boot=clock.timing(start),epochs=[])
    results=[]
    try:
        for epoch,order in enumerate(table):
            item={}
            if epoch:
                prior.ref.timed(item,"remap",active.move,order)
            observed,digest=prior.ref.timed(item,"replay",replay,active,slots,expected)
            check(observed==batch)
            results.append(digest)
            timing["epochs"].append(item)
        start=clock.now()
        logs,work=active.finish()
        timing.update(shutdown=clock.timing(start),workers=work)
    except BaseException:
        active.abort()
        raise
    check(len(set(results))==1)
    return logs,results[0],timing


def account(logs,epoch,order,slots,workers,costs,last):
    seen={}
    for i,epochs in logs.items():
        for op,version,j,down,charge in epochs[epoch]:
            cell=seen.setdefault((op,version),{})
            check((i,j) not in cell and down in (0,1))
            cell[i,j]=charge
    by_source={str(i):Counter() for i in (1,2)}
    edited=0
    for k,(src,slot,donor) in enumerate(prior.schedule(),start=1):
        if not src:
            continue
        holder=slots[slot] if slot!=w.VOID else 0
        path=t.live.required(order,holder)
        entries=seen.pop((w.CACHED,k))
        check(set(entries)==path|{(y,x) for x,y in path})
        total=sum(entries.values())
        stats=by_source[str(src)]
        stats["frames"]+=len(entries)
        if holder:
            who,fee=costs[edited]
            check(who==holder and total==fee*len(path))
            edited+=1
            stats["edits"]+=total
        else:
            check(total==x.cold(workers,order,(src,)))
            stats["cold"]+=total
    check(edited==len(costs))
    final=seen.pop((0,0) if last else (d.MOVE,epoch+1))
    check(sum(final.values())==(w.DEVICES*w.HEADER.size if last else t.MOVE) and not seen)
    return by_source


def run(repo):
    start=clock.now()
    (blocks,workers,slots),_,second,controls,public,train=x.select(repo)
    phase=clock.now()
    (_,expected,_),setup=prior.s.load(repo)
    weights=Counter()
    for owner,price in second:
        weights[owner]+=price
    controls["hindsight_edits"]=b.by_weight(weights)
    table=list(dict.fromkeys(controls.values()))+[d.ORIGINAL]
    check(table[0]==d.ORIGINAL and len(table)>2)
    logs,digest,exchange=visit(blocks,slots,expected,table,second)
    audit_start=clock.now()
    details=[]
    for i,order in enumerate(table):
        by_source=account(logs,i,order,slots,workers,second,i+1==len(table))
        edit=sum(v["edits"] for v in by_source.values())
        cold=sum(v["cold"] for v in by_source.values())
        check(edit==b.cost(weights,order))
        charge=2*t.MOVE if order!=d.ORIGINAL else 0
        details.append(dict(order=t.root(order),sources=by_source,cold=cold,edits=edit,
                            preload=edit+details[0]["cold"]+charge if details else edit+cold,
                            remap_first=edit+cold+charge))
    check(details[0]==details[-1])
    paid={}
    for name,order in controls.items():
        i=table.index(order)
        paid[name]=dict(position=i,preload_saving=details[0]["preload"]-details[i]["preload"],
                        remap_first_saving=details[0]["remap_first"]-details[i]["remap_first"])
    result=dict(decisions=sha256((t.HERE/"selection.json").read_bytes()).hexdigest(),observed=t.root(second),
          full_traffic=public["digest"],cases=434*len(table),outcome=digest,profile=details,
          policies=paid,moves=len(table)-1,move_bytes=(len(table)-1)*t.MOVE,preloaded_systems=2,
          shutdown=w.DEVICES*w.HEADER.size,bootstrap=sum(map(len,blocks.values()))+w.DEVICES)
    return result,dict(selection=train,oracle=setup,live=exchange,checks=clock.timing(audit_start),
                       additional=clock.timing(phase),total=clock.timing(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
