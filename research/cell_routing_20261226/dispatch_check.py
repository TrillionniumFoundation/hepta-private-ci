"""Independent truth enumeration and order certificate for the dispatch budgets."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
from fractions import Fraction

from massive_data import checked
from massive_panel import body,digest,require
from risk_input import inputs
from risk_extrema import all_actions,bound,delta,move,small,structure,uniform,worst

PIN="204cd8222df23f4887ebc58f97d11b0730b018b59743441278609acc1d52487b"


def recount(panel,seed,rows,truth):
    ledger=[[0,0,0,0,0] for _ in range(10)]
    wallets=[(0,)*6 for _ in ledger]
    trace=sha256()
    items=sorted(range(len(rows)),key=lambda i:rows[i].index)
    if seed=="desc":
        items.reverse()
    elif seed!="asc":
        def order(i):
            v="/".join(("hepta-order-v1",panel,str(seed),str(rows[i].index)))
            return sha256(v.encode("utf-8")).hexdigest(),rows[i].index
        items.sort(key=order)
    modes=(0,None,None,None,0,0,0,1,1,1)
    masked=0
    for j in items:
        o=rows[j]
        accepted=[all_actions(o,m,n) for m,n in zip(wallets,modes,strict=True)]
        masks=[]
        for seq in accepted:
            word=0
            for a in seq:
                word|=1<<a
            masks.append(word)
        choices=[]
        for k in range(1,10):
            if o.old:
                proposed=(o.vote,o.a,o.b)
            elif [o.common,o.separate,True][(k-1)%3]:
                proposed=(o.merged,)
            else:
                proposed=()
            keep=[x for x in proposed if masks[k]&(1<<x)]
            choices.append(keep[0] if keep else -3)
        trace.update(pack("<I",o.index))
        trace.update(pack("<10H",*masks))
        trace.update(pack("<9b",*choices))
        y=truth[j]
        ceiling=y if y in accepted[0] else -3
        trace.update(pack("<bb",y,ceiling))
        for k,x in enumerate((ceiling,*choices)):
            wallets[k]=move(o,y,x,wallets[k])
            spend=delta(x,y)
            cost=ledger[k]
            cost[0]+=int(x>=0 and x==y)
            for i,z in enumerate(spend,1):
                cost[i]+=z
            cost[-1]=max(cost[-1],-min(wallets[k]))
            if modes[k] is not None:
                require(min(wallets[k])>=-modes[k],"actual limit")
        masked+=10
    require(ledger[0][0]==bound(rows,truth,items),"witnesses")
    return ledger,trace.hexdigest(),masked


def check_panel(name,record,groups,labels):
    rows=[]
    masks=0
    actual=record["groups"]
    require(len(actual)==10,"domains")
    for o,t,found in zip(groups,labels,actual,strict=True):
        ref=found["reference"]
        data=structure(o,t)
        v=uniform(o,t)
        require(v==Fraction(*found["permutation"]["expected"]) and data["low"]<=v<=data["high"],
                "mean")
        require(data["old_hits"]+data["new_hits"]==found["unrestricted"],"raw")
        for i,seed in enumerate(["asc","desc",*range(16)]):
            table,stamp,c=recount(name,seed,o,t)
            require(table==found["stats"][i] and stamp==found["traces"][i],"complete trace")
            require(data["low"]<=table[0][0]<=data["high"],"range")
            masks+=c
        rows.append(dict(**data,minimum=ref[0]+1,expected=str(v)))
    return dict(groups=rows,verified_sets=masks,low=sum(r["low"] for r in rows),
                high=sum(r["high"] for r in rows),
                mean=str(sum(Fraction(r["expected"]) for r in rows)),
                always=sum(r["low"]>=r["minimum"] for r in rows),
                ever=sum(r["high"]>=r["minimum"] for r in rows),
                never=[j for j,r in enumerate(rows) if r["high"]<r["minimum"]])


def run(report,*args):
    r=checked(Path(report),PIN)
    require(r["orders"]==["asc","desc",*range(16)],"orders")
    panels={}
    for p,groups,labels,_ in inputs(*args):
        require(digest(groups)==r["input"][p],"offer identity")
        panels[p]=check_panel(p,r["panels"][p],groups,labels)
    return dict(report=PIN,panels=panels,small=small(),
                confirmed_sets=sum(r["verified_sets"] for r in panels.values()),
                cached_truth_tables=worst.cache_info().currsize,truth_cases=17)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
