"""Charge every edge, check the planned arm against all 72 layouts, and meter recovery."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

from . import collect as c
from ..student_teacher_coldmeta import run as m

p,w,t,b,check=c.p,c.w,m.t,m.b,c.check
clock=m.clock
HERE=Path(__file__).parent
FILES=("__init__.py","PLAN.md","peer.py","collect.py","run.py","test_run.py",
       "../student_teacher_coldmeta/run.py","../student_teacher_coldmeta/results.json",
       "../student_teacher_treecert/wire.py")
SWITCH=w.DEVICES*(2*w.HEADER.size+1)
POLL=5*(2*w.HEADER.size)+12


def hashes():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def axis(j,k):
    return tuple(k if i==j else 0 for i in range(3))


def checkpoint(frame,epoch,choice,workers):
    route=(0,*p.order(choice))
    check(b.profile(route[1:])==b.profile(p.IDS))
    total=0
    local=Counter()
    for src in range(3):
        version=3*epoch+src+1
        systems={}
        for i in reversed(p.IDS):
            data=workers[route[i]].bases[src]
            for j in w.children(i):
                data=w.add(data,systems[j])
            systems[i]=data
            charge=t.live.fee(data)
            owner,parent=route[i],route[w.parent(i)]
            frame[parent,w.CACHED,version,owner,1,w.HEADER.size]+=1
            frame[owner,w.CACHED,version,parent,0,charge-w.HEADER.size]+=1
            local[parent]+=charge
            total+=charge
    return total,tuple(local[j] for j in p.SITES)


def validate(workers,ledger,choice,logs):
    frame=Counter()
    old=p.ZERO
    costs=[]
    moves=0
    for epoch,target in enumerate((*p.ROUNDS,choice,p.ZERO)):
        if old!=target:
            moves+=1
            for i,j in t.live.required(p.order(old),0):
                frame[i,p.MOVE,moves,j,1,w.HEADER.size+1]+=1
                frame[j,p.MOVE,moves,i,0,w.HEADER.size]+=1
        old=target
        amount,row=checkpoint(frame,epoch,target,workers)
        costs.append(amount)
        if epoch<len(p.ROUNDS):
            check(ledger[epoch]==row)
            for i,j,n in ((0,1,2),(0,2,1),(1,3,1),(1,4,1),(2,5,1)):
                frame[i,p.POLL,epoch+1,j,1,w.HEADER.size]+=1
                frame[j,p.POLL,epoch+1,i,0,w.HEADER.size+2*n]+=1
    for i,j in t.live.required(p.IDS,0):
        frame[i,0,0,j,1,w.HEADER.size]+=1
    actual=Counter((i,*entry) for i in logs for entry in logs[i])
    check(actual==frame and max(frame.values())==1)
    total=sum(event[-1] for event in actual)
    close=w.HEADER.size*w.DEVICES
    check(total==sum(costs)+moves*SWITCH+6*POLL+close)
    return dict(cold=costs,moves=moves,control=moves*SWITCH,survey=6*POLL,teardown=close,
                frames=len(actual),wire=total)


def pay(costs,selected,saving,move):
    # k further validations after the six probes, then restore. Activation already includes k=1.
    home=costs[0]
    last=p.ROUNDS[-1]
    check(len(costs)==6 and last!=p.ZERO)
    control=move*(5+(last!=selected)+(selected!=p.ZERO))
    totals={}
    for required in (0,1,6):
        setup=sum(costs)+6*POLL-required*home
        if saving>0:
            first=max(1,(setup+control)//saving+1)
            check(first*saving>setup+control and (first==1 or (first-1)*saving<=setup+control))
        else:
            first=None
        totals[required]=dict(first_positive_extra=first,zero=-setup-6*move,
                  one=saving-setup-control,ten=10*saving-setup-control,
                  hundred=100*saving-setup-control)
    return dict(price=move,control=control,required=totals)


def enumerate_all(workers,ledger,selected,live):
    matrix=c.prices(ledger)
    changes=[[row[k]-row[0] for k in range(len(row))] for row in matrix]
    # Explicit index access avoids dependence on encounter order.
    check(all(list(row)==list(range(n)) for row,n in zip(matrix,p.LIMIT,strict=True)))
    base=live["cold"][0]
    prices={}
    for choice in p.ALL:
        price=m.x.cold(workers,p.order(choice),range(3))
        check(price==base+sum(table[k] for k,table in zip(choice,changes,strict=True)))
        prices[choice]=price
    check(min(prices,key=lambda key:(prices[key],key))==selected)
    check([prices[v] for v in (*p.ROUNDS,selected,p.ZERO)]==live["cold"])
    single=min(prices[k] for k in prices if sum(bool(i) for i in k)<=1)
    saving=base-prices[selected]
    bills={name:pay(live["cold"][:6],selected,saving,move)
           for name,move in (("compact",SWITCH),("generic",t.MOVE))}
    check(7*base-live["wire"]+live["teardown"]+live["cold"][-1]==
          bills["compact"]["required"][6]["one"])
    return dict(all=len(prices),digest=t.root(list(prices.values())),branch_changes=changes,
                lowest=prices[selected],single=single,maximum=max(prices.values()),original=base,
                savings=saving,bills=bills,branch_hash=t.root(ledger),choice=list(selected))


def run(repo):
    files=hashes()
    start=clock.now()
    blocks,workers,_=t.dataset(repo)
    prep=clock.timing(start)
    stamp=clock.now()
    ledger,selected,out,logs,cpu=c.run(blocks)
    elapsed=clock.timing(stamp)
    stamp=clock.now()
    live=validate(workers,ledger,selected,logs)
    summary=enumerate_all(workers,ledger,selected,live)
    evaluate=clock.timing(stamp)
    stamp=clock.now()
    (_,truth,_),_=t.prior.s.load(repo)
    expected=[truth[i-1] for i,_ in m.BASE]*8
    check([m.digest(values) for values in out]==expected and files==hashes())
    return dict(files=files,verified=len(out),outcomes=t.root(expected),payload=live,
                bootstrap=w.DEVICES+sum(map(len,blocks.values())),summary=summary),dict(
                material=prep,live=elapsed,peer_cpu=cpu,all_layouts=evaluate,
                reference=clock.timing(stamp),total=clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
