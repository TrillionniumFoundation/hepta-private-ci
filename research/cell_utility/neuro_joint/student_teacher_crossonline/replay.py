"""Independent integer reference for committed peer packets. This module never calls a Gate."""
from bisect import bisect_right
from functools import lru_cache
from hashlib import sha256
import json
from math import isqrt,lcm
from pathlib import Path
from random import Random
from struct import pack

import numpy as np

from ..student_teacher_crossmix import independent as alt

HERE=Path(__file__).parent
ROOT=HERE.parent/"student_teacher_crossmix"
Q=65536
R=2**64
check=alt.check
ORDER=("local","shared","local_restart","shared_restart","frozen","pooled","equal","attribute")
EXTRA=("known_mixture","known_endpoint","first")


@lru_cache(maxsize=65536)
def fraction(bits):
    n=1<<56
    x=1<<55
    value=n
    for j in reversed(range(16)):
        x=isqrt(x*n)
        if (bits>>j)&1:
            value=(value*x)>>56
    return value


class Weights:
    def __init__(self,shift):
        self.shift=shift
        self.cost=[[0 for _ in range(8)] for _ in range(4)]
        self.cuts=[None]*4

    def play(self,cls,paths,coin):
        if self.cuts[cls] is None:
            offset=min(self.cost[cls])
            terms=[]
            for n in self.cost[cls]:
                i,j=divmod(n-offset,65536)
                terms.append(fraction(j)>>i)
            self.cuts[cls]=[sum(terms[:k])*R//sum(terms) for k in range(9)]
        edge=self.cuts[cls]
        j=bisect_right(edge,coin)-1
        selected=paths[j]
        same=[i for i,label in enumerate(paths) if label==selected]
        mass=sum(edge[k+1]-edge[k] for k in same)
        mask=sum(1<<k for k in same)
        d=(mass<<(3+self.shift))+R
        step=(16*Q*R+d)//(2*d)
        return selected,(cls,mask,same,step)

    def incorporate(self,pending,bit):
        c,mask,ids,step=pending
        if not bit and len(ids)<8:
            for i in ids:
                self.cost[c][i]+=step
            self.cuts[c]=None
        return mask|(c<<8)|(bit<<10)


def catalog():
    metadata=json.loads((ROOT/"models.json").read_bytes())["models"]["012"]
    pooled,*local=metadata["full"]
    w=[pooled]+[[sum(local[k][i] for k in range(3) if (mask>>k)&1)
                 for i in range(85)] for mask in range(1,8)]
    # Recreate all path scores and both Bayes-optimal restricted gates.
    books=[]
    totals=np.zeros((4,4,8),np.int64)
    for n in (4,5):
        tables,_=alt.events(n)
        for dense in tables:
            _,points=alt.decode(n,dense)
            key=len(books)
            rows=[]
            cuts=[]
            sizes=[]
            weight=0
            for matrix,(counts,rule) in sorted(points.items()):
                x=np.frombuffer(matrix,dtype="u1").reshape(7,85)
                cls=int(x[0,16]>0)+2*int(x[0,3])
                picks=tuple(map(int,(x@np.array(w,np.int64).T).argmax(axis=0)))
                totals[key,cls]+=counts[list(picks)]
                fixed=(picks[metadata["route"][cls]],picks[0],picks[7],rule)
                rows.append((matrix,cls,picks,fixed,key))
                weight+=int(counts.sum())
                cuts.append(weight)
                sizes.append(np.cumsum(counts).tolist())
            books.append((rows,cuts,sizes))
    common=lcm(*(ends[-1] for _,ends,_ in books))
    mix=sum(side*(common//bounds[-1]) for side,(_,bounds,_) in zip(totals,books,strict=True))
    return books,tuple(map(int,mix.argmax(axis=1))),totals.argmax(axis=2).tolist()


def series(seed,books,t):
    devices=[]
    for device in range(3):
        def draw(label):
            return Random(seed+b"/three-peer/v1/"+label+bytes((t,device)))
        events=[]
        for k,(rows,cuts,weights) in enumerate(books):
            rng=draw(b"case"+bytes([k]))
            value=cuts[-1]
            for _ in range(128):
                slot=value
                while slot>=value:
                    slot=rng.getrandbits(value.bit_length())
                group=bisect_right(cuts,slot)
                within=slot-(cuts[group-1] if group else 0)
                events.append((rows[group],bisect_right(weights[group],within)))
        perm=list(range(512))
        g=draw(b"shuffle")
        for i in range(511,0,-1):
            j=g.randrange(i+1)
            perm[i],perm[j]=perm[j],perm[i]
        indices=(perm,list(range(512)),[(i+128*device)%512 for i in range(512)])
        coins=draw(b"coin")
        tickets=[coins.getrandbits(64) for _ in events]
        devices.append([[(*events[j],tickets[i]) for i,j in enumerate(order)] for order in indices])
    return devices


def reapply(seed,record):
    n=record["campaigns"]
    check(len(seed)==32 and record["seed"]==sha256(seed).hexdigest())
    check(record["methods"]==list(ORDER) and record["schedules"]==["shuffled","aligned","offset"])
    check(record["cases"]==n*3*3*512 and record["decisions"]==n*3*3*512*8)
    check(record["bytes"]==dict(model=4092,peer=20*record["cases"],context=604*record["cases"],
                                reply=record["cases"],chosen=8*record["cases"]))
    body=sha256()
    peers=[sha256() for _ in range(3)]
    books,fixed,known=catalog()
    # Save predictions, hidden intent, path offers and signature in memory only.
    data=np.empty((3,n,3,512,22),np.uint8)
    for t in range(n):
        series_by_device=series(seed,books,t)
        for kind in range(3):
            local=[Weights(4) for _ in peers]
            shared=Weights(5)
            for tick in range(512):
                if tick%128==0:
                    separate=[Weights(3) for _ in peers]
                    restart=Weights(4)
                claims=[]
                for d in range(3):
                    (raw,c,routes,fallback,endpoint),goal,u=series_by_device[d][kind][tick]
                    body.update(raw+u.to_bytes(8,"little")+b"\1")
                    gates=(local[d],shared,separate[d],restart)
                    picked,updates=zip(*(bank.play(c,routes,u) for bank in gates),strict=True)
                    claims.append((picked,updates,gates,goal,fallback))
                    data[kind,t,d,tick]=(*picked,*fallback,routes[fixed[c]],routes[known[endpoint][c]],
                                        0,c,endpoint,goal,*routes)
                for d,(picked,updates,gates,goal,passive) in enumerate(claims):
                    bits=[int(label==goal) for label in picked]
                    body.update(bytes((*picked,*passive,sum(b<<i for i,b in enumerate(bits)))))
                    receipts=[model.incorporate(change,bit) for model,change,bit in
                              zip(gates,updates,bits,strict=True)]
                    peers[d].update(pack("<HBBHHH",t,kind,d,tick,receipts[1],receipts[3]))
            for d in range(3):
                arrays=[bank.cost for bank in (local[d],shared,separate[d],restart)]
                peers[d].update(json.dumps(arrays,separators=(",",":")).encode())
    check(body.hexdigest()==record["digest"])
    check([h.hexdigest() for h in peers]==record["workers"])
    return data,dict(common=fixed,endpoint=known)
