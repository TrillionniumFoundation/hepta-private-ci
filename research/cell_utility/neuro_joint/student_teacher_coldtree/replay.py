"""Replay the cold-optimal original, slot-count and history depth groups with the actual owner tree."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

from . import exclude as e

r,t,b,d,x,check=e.r,e.t,e.b,e.d,e.x,e.check
live,clock=t.live,r.clock


def representatives(options,slots,batch):
    weight=Counter()
    for k,v in batch:
        weight[k]+=v
    def locate(order):
        selected=[i for i,other in enumerate(options) if r.profile(order)==r.profile(other)]
        check(len(selected)==1)
        return selected[0]
    return [locate(d.ORIGINAL),locate(b.by_weight(Counter(slots))),locate(b.by_weight(weight))]


def run(repo,scratch):
    stamp=clock.now()
    blocks,workers,slots,batch,public,options=e.material(repo,scratch)
    (_,truth,_),_clock=t.prior.s.load(repo)
    indices=representatives(options,slots,batch)
    table=[d.ORIGINAL,*(options[i] for i in indices),d.ORIGINAL]
    prep=clock.timing(stamp)
    times={}
    start=clock.now()
    node=live.l.Live(blocks)
    times["boot"]=clock.timing(start)
    try:
        for epoch,order in enumerate(table):
            tick={}
            if epoch:
                live.ref.timed(tick,"remap",node.move,order)
            measured,restored=live.cycle(node,slots,tick)
            check(measured==batch and restored==truth)
            times[str(epoch)]=tick
        start=clock.now()
        logs,worker_cpu=node.finish()
        times["stop"]=clock.timing(start)
        times["workers"]=worker_cpu
    except BaseException:
        node.abort()
        raise
    report=[]
    for epoch,(order,name) in enumerate(zip(table,("original","original","slots","history","restore"),strict=True)):
        totals,prices=live.account(epoch,order,slots,logs,batch)
        before=public["paths"][name]
        check(totals["cold"]==x.cold(workers,order,range(3)))
        check(t.root(prices)==before["prices"] and totals["cold"]<=before["bytes"]["cold"])
        price=totals["data"]+(2*t.MOVE if order!=d.ORIGINAL else 0)
        report.append(dict(bytes=totals,old=name,cold_saved=before["bytes"]["cold"]-totals["cold"],
                           plus_return=price,selection=None if epoch in (0,4) else indices[epoch-1]))
    result=dict(versions=len(table)*len(truth),outcomes=t.root(truth),
           selection=sha256((r.HERE/"selection.json").read_bytes()).hexdigest(),
           reports=report,transitions=4,move_total=4*t.MOVE,
           bootstrap=24+sum(map(len,blocks.values())),teardown=24*t.w.HEADER.size)
    return result,dict(material=prep,live=times,total=clock.timing(stamp))


if __name__=="__main__":
    t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
