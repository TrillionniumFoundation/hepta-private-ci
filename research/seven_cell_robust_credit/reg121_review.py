"""Replay every peer question from the two ends and reject changed timing, identity or replies."""
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from itertools import product
import json,sys
from reg121_judge import adjudicate
from reg121_freeze import read,sets,DOMAINS,FROZEN
from lineage_source import check,wire,digest

ALL=(*DOMAINS,"pilot")


def take(events,slot,items):
    seq=iter(events)
    def exchange(reply):
        q,r=next(seq)
        check(reply(q)==r)
    out=adjudicate(slot,items,exchange)
    check(next(seq,None) is None)
    return out


def changes(events):
    altered=[]
    for e in range(len(events)):
        x=deepcopy(events)
        x[e][1][-1]="wrong"
        altered.append(x)
    for a,b in ((1,2),(7,8),(16,17),(26,28),(27,29)):
        x=deepcopy(events)
        x[a],x[b]=x[b],x[a]
        altered.append(x)
    fresh=deepcopy(events)
    q=fresh[8][0].rsplit(" ",1)[0]+" "+fresh[7][0].rsplit(" ",1)[-1]
    fresh[8]=[q,[q,"observed"]]
    altered.append(fresh)
    stale=deepcopy(events)
    q=stale[7][0].rsplit(" ",1)[0]+" "+"0"*64
    stale[7]=[q,[q,"observed"]]
    altered.append(stale)
    return altered


def replay(domain,plans,rows,labels,assigned):
    owner=Path("reg121_"+domain+".jsonl").read_bytes()
    messages=[json.loads(v) for v in owner.splitlines()]
    check(owner==b"".join(map(wire,messages)))
    ready,name,source,slots,binary=messages[0]
    check(ready=="ready" and source==domain and binary=="c372b70c277eb956569103bcfbb284ba2d1fc4ff240283de72322240c9caa6e5")
    check(len(messages)==len(slots)+2 and messages[-1][:2]==["done",name])
    check(slots==list(range(2 if source=="pilot" else 8)))
    host=actor=overhead=refused=0
    complete=[]
    used=set()
    for k in range(0,len(slots),4):
        part=read(domain+str(k//4))
        check(part["owner"]==sha256(owner).hexdigest() and part["start"]==k and part["domain"]==source)
        for i,record in enumerate(part["groups"],k):
            kind,claim,pin,elapsed=messages[i+1]
            data,seq=record["cost"],record["events"]
            check(kind=="panel" and data["slot"]==i and pin==digest(data))
            check(len(seq)==30 and sha256(b"".join(map(wire,seq))).hexdigest()==data["events"]==claim["journal"])
            ids=seq[0][1]
            check(len(set(ids))==9 and used.isdisjoint(ids))
            used.update(ids)
            if domain=="pilot":
                items=[(digest(["synthetic",i,j]),0,1,int(i==0)) for j in range(9)]
            else:
                check(digest(ids)==assigned[domain][i])
                obj=plans[domain]["slots"][i]
                indices=obj["a"]+obj["b"]+[obj["c"]]
                items=[(uid,*rows[j][:2],labels[j]) for uid,j in zip(ids,indices,strict=True)]
            check(take(seq,i,items)==claim)
            for changed in changes(seq):
                try:
                    take(changed,i,items)
                except ValueError:
                    refused+=1
                else:
                    raise AssertionError("altered peer record accepted")
            t=data["clock"]
            check(all(a[0]<b[0] and a[1]<=b[1] and a[2]<=b[2] for a,b in zip(t,t[1:])))
            host+=t[-1][2]-t[0][2]
            actor+=t[-1][1]-t[0][1]
            overhead+=elapsed
            complete.append([claim["proposal"],claim["action"],claim["correct"],claim["receipts"]])
    check(len(complete)==len(slots) and len(used)==9*len(slots))
    check(0<overhead<=messages[-1][-1])
    return dict(cpu_driver_us=host,cpu_children_us=actor,channel_ns=messages[-1][-1],
                panels_ns=overhead,actual=complete,mutations_rejected=refused)


def main():
    f=read("frozen")
    check(digest(f)==FROZEN)
    raw=read("labels")
    check(f["frame"]==raw["frame"] and f["orders"]==raw["orders"])
    labels=list(map(int,raw["labels"]))
    check(len(labels)==1296 and set(labels)=={0,1})
    plans=sets(f["results"])
    check(digest(plans)==read("freeze")["assignment"])
    return {d:replay(d,plans,f["results"],labels,raw["assigned"]) for d in ALL}


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
