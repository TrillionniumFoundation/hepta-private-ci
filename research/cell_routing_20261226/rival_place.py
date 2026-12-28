"""Balance the scheduling of movable public rows. Never change who may withdraw them."""
from dataclasses import replace
from math import ceil
import numpy as np

from massive_panel import require

CODES=(1,2,4,8)


def adjacency(g):
    links=[set() for r in g.u]
    for a,b in zip(g.first.tolist(),g.last.tolist(),strict=True):
        links[a].add(b)
        links[b].add(a)
    return links


def work(g):
    weights=1+np.bincount(np.r_[g.first,g.last],minlength=len(g.u))
    row=[int(sum(g.peers==k)) for k in CODES]
    units=[int(weights[g.peers==k].sum()) for k in CODES]
    return dict(rows=row,units=units,traffic=g.traffic())


def place(g):
    links=adjacency(g)
    n=len(links)
    cost=[1+len(z) for z in links]
    target=[n//4+int(j<n%4) for j in range(4)]
    load=[0]*4
    use=[0]*4
    peers=[-1]*n
    for i in sorted(range(n),key=lambda i:(-cost[i],i)):
        j=min((p for p in range(4) if use[p]<target[p]),key=lambda p:(load[p],use[p],p))
        peers[i]=j
        use[j]+=1
        load[j]+=cost[i]
    cap=max(max(load),ceil(11*sum(cost)/40))
    before=work(replace(g,peers=np.array([CODES[j] for j in peers],int)))
    def fan(i):
        return len({peers[j] for j in links[i]}-{peers[i]})
    def crossing(i):
        return sum(peers[j]!=peers[i] for j in links[i])
    path=[]
    # One sweep tries a single vertex at a time. Consider every other shard.
    # Each accepted swap strictly improves (destination scalars, cut edges).
    while True:
        changes=0
        for i in range(n):
            p=peers[i]
            best=(0,0,n)
            for j in range(n):
                q=peers[j]
                if p==q:
                    continue
                d=cost[i]-cost[j]
                if max(load[p]-d,load[q]+d)>cap:
                    continue
                affected=links[i]|links[j]|{i,j}
                old=sum(map(fan,affected))
                prev=crossing(i)+crossing(j)
                peers[i],peers[j]=q,p
                delta=sum(map(fan,affected))-old
                edges=crossing(i)+crossing(j)-prev
                peers[i],peers[j]=p,q
                best=min(best,(delta,edges,j))
            if best[:2]<(0,0):
                j=best[2]
                q=peers[j]
                peers[i],peers[j]=q,p
                load[p]+=cost[j]-cost[i]
                load[q]+=cost[i]-cost[j]
                changes+=1
        step=(sum(map(fan,range(n))),sum(map(crossing,range(n)))//2)
        if not changes:
            break
        if path:
            require(step<path[-1],"strict improvement")
        path.append(step)
    out=replace(g,peers=np.array([CODES[p] for p in peers],int))
    after=work(out)
    require(after["rows"]==target and after["units"]==load and
            (after["traffic"]["scalars"],after["traffic"]["cross"])==step,"schedule")
    return out,dict(initial=before,balanced=after,source=work(g),cap=cap,path=path,partition=peers)
