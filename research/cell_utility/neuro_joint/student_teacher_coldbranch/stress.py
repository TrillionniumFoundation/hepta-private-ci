"""Try all one-slot changes only after the old three-base choice has been frozen."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

from . import run as m

p,w,t,check=m.p,m.w,m.t,m.check
HERE=m.HERE


def price(value):
    check(value.shape==(w.SIZE,) and int(value.max())<=32767 and int(value.min())>=0)
    raw=value.astype("<i2").tobytes()
    check(len(raw)==w.GRAM.size)
    return 2*w.HEADER.size+min(w.GRAM.size,len(zlib.compress(raw,1)))


def groups(route):
    return tuple(tuple(sorted(route[j-1] for j in p.IDS if w.contains(i,j))) for i in p.IDS)


class Index:
    """Cache only offline auditor computations. Never made available to the quote collector."""
    def __init__(self,workers):
        self.layout={k:groups(p.order(k)) for k in p.ALL}
        self.sets=sorted(set(g for row in self.layout.values() for g in row))
        self.uses={i:[g for g in self.sets if i in g] for i in p.IDS}
        self.scopes={s:set().union(*(self.layout[k][i-1] for k in p.ALL for i in w.children(s)))
                     for s in p.SITES}
        check(sum(map(len,self.scopes.values()))==len(set().union(*self.scopes.values())))
        self.rate={}
        self.grams={}
        for g in self.sets:
            total=0
            for src in range(3):
                a=np.array([workers[i].bases[src] for i in g],dtype=np.int32)
                row=a.sum(axis=0,dtype=np.int32)
                charge=price(row)
                self.grams[g,src]=(row,charge)
                total+=charge
            self.rate[g]=total

    def update(self,i,src,delta):
        cost=self.rate.copy()
        for g in self.uses[i]:
            row,fee=self.grams[g,src]
            cost[g]+=price(row+delta)-fee
        return cost

    def evaluate(self,rate):
        direct={k:sum(rate[g] for g in sequence) for k,sequence in self.layout.items()}
        by_site=[]
        for j,(s,n) in enumerate(zip(p.SITES,p.LIMIT,strict=True)):
            by_site.append([sum(rate[self.layout[m.axis(j,k)][i-1]] for i in w.children(s))
                            for k in range(n)])
        for arm,price in direct.items():
            check(price-direct[p.ZERO]==sum(row[i]-row[0] for i,row in zip(arm,by_site,strict=True)))
        return direct,by_site


def examine(index,chosen,before,site_before,who,src,delta):
    touched=tuple(j for j,s in enumerate(p.SITES) if who in index.scopes[s])
    check(len(touched)<=1)
    active=bool(delta.any())
    rates=index.update(who,src,delta)
    prices,site_after=index.evaluate(rates)
    winner=min(p.ALL,key=lambda k:(prices[k],k))
    effect=prices[chosen]-prices[winner]
    valid=effect==0
    changed=[]
    certified=True
    local=0
    for j,(prior,now,k) in enumerate(zip(site_before,site_after,chosen,strict=True)):
        check(prior[k]==min(prior))
        diffs=[b-a for a,b in zip(prior,now,strict=True)]
        gap=min(v-prior[k] for i,v in enumerate(prior) if i!=k)
        if max(diffs)-min(diffs)>gap:
            certified=False
        if max(diffs)>min(diffs):
            changed.append(j)
        local+=now[k]-min(now)
    check(set(changed)<=set(touched) and (not certified or valid) and effect==local)
    check(active or before==prices)
    return dict(events=1,changed_input=int(active),exposed=int(bool(touched)),needs_check=int(active and bool(touched)),
                relative_shift=int(bool(changed)),certified=int(certified),winner_changed=int(winner!=chosen),
                loss=int(not valid),regret=effect,old_gain=prices[p.ZERO]-prices[chosen],
                best_gain=prices[p.ZERO]-prices[winner],worse_than_original=int(prices[chosen]>prices[p.ZERO]))


def run(repo):
    start=m.clock.now()
    files=m.hashes()
    raw=(HERE/"results.json").read_bytes()
    fixed=json.loads(raw)
    check(fixed["files"]==files)
    selected=tuple(fixed["summary"]["choice"])
    _,workers,slots=t.dataset(repo)
    setup=m.clock.timing(start)
    stamp=m.clock.now()
    index=Index(workers)
    base,local=index.evaluate(index.rate)
    check(t.root(list(base.values()))==fixed["summary"]["digest"])
    check(selected==min(p.ALL,key=lambda k:(base[k],k)))
    precompute=m.clock.timing(stamp)
    stamp=m.clock.now()
    outputs={}
    peak={}
    rows=[]
    for src,k,donor in t.prior.schedule():
        if k==w.VOID:
            continue
        who=slots[k]
        worker=workers[who]
        delta=-np.array(worker.moments[k,src],dtype=np.int32)
        if donor!=w.VOID:
            delta+=np.asarray(worker.moments[k,donor],dtype=np.int32)
        item=examine(index,selected,base,local,who,src,delta)
        rows.append(item)
        scope=next((s for s in p.SITES if who in index.scopes[s]),None)
        for tag in ("all","withdraw" if donor==w.VOID else "swap",f"source/{src}",f"site/{scope}"):
            outputs.setdefault(tag,Counter()).update(item)
            peak[tag]=max(peak.get(tag,0),item["regret"])
    for tag,stats in outputs.items():
        stats["maximum_regret"]=peak[tag]
        check(stats["regret"]==stats["best_gain"]-stats["old_gain"])
    check(outputs["all"]["events"]==len(rows)==648 and files==m.hashes())
    return dict(choice=sha256(raw).hexdigest(),digest=t.root(rows),groups=len(index.sets),
                comparisons=len(rows)*len(p.ALL),summaries=outputs),dict(setup=setup,compile=precompute,
                verify=m.clock.timing(stamp),total=m.clock.timing(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
