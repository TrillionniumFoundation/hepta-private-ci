"""Controlled public-data protocol for merging sparse counts. No producer authentication."""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct
import json
from pathlib import Path
import sys

from block_sources import examples,prefix
from block_trial import CORPUS
from context_histogram import CAP,pack_counts,valid
from massive_panel import body,digest,require

HEADER=Struct("<4sHH32sHHII")
ENTRY=Struct("<II")
V=28
VERSION=1
MARKER=b"CH27"


@dataclass(frozen=True)
class Plan:
    scope: str
    counts: tuple
    rows: int


def source(path):
    raw=Path(path).read_bytes()
    require(sha256(raw).hexdigest()==CORPUS,"public panel")
    return json.loads(raw)


def partition(corpus,size,num):
    require(size in (32,96,256) and num in (1,2,4,8),"design")
    data=prefix(corpus["train"],size)
    pieces=[[] for _ in range(num)]
    assigned=[]
    for i,s in enumerate(data):
        pieces[i%num].extend(examples(s))
        assigned.append((i,i%num,digest(s)))
    counts=tuple(map(len,pieces))
    require(sum(counts)==corpus["details"]["train"][str(size)]["events"],"events")
    return Plan(digest([CORPUS,size,num,assigned]),counts,len(data)),pieces


def packet(plan,node,events):
    require(0<=node<len(plan.counts) and len(events)==plan.counts[node],"partition count")
    rows=pack_counts(V,events)
    entries=[((a*V+b)*V+k,x) for a,b,n,y in rows for k,x in enumerate(y) if x]
    head=HEADER.pack(MARKER,VERSION,V,bytes.fromhex(plan.scope),node,len(plan.counts),
                     len(events),len(entries))
    return head+b"".join(ENTRY.pack(*p) for p in entries)


def read(plan,raw):
    require(type(raw) is bytes and len(raw)>=HEADER.size,"packet")
    tag,version,v,scope,node,size,count,n=HEADER.unpack_from(raw)
    require((tag,version,v,scope,size)==(MARKER,VERSION,V,bytes.fromhex(plan.scope),
                                      len(plan.counts)),"scope")
    require(node<size and count==plan.counts[node] and 0<n<=min(V**3,count) and
            len(raw)==HEADER.size+ENTRY.size*n,"dimensions")
    last=-1
    entries={}
    remaining=count
    for key,m in ENTRY.iter_unpack(raw[HEADER.size:]):
        require(last<key<V**3 and 0<m<=remaining,"canonical")
        remaining-=m
        last=key
        entries[key]=m
    require(not remaining,"mass")
    return node,entries


def merge(plan,raws,withdrawn=frozenset()):
    nodes=set(range(len(plan.counts)))
    require(type(withdrawn) is frozenset and withdrawn<=nodes,"withdrawn")
    pending=nodes-withdrawn
    require(len(raws)==len(pending),"cardinality")
    counts={}
    total=0
    for raw in raws:
        i,d=read(plan,raw)
        require(i in pending,"duplicate or withdrawn")
        pending.remove(i)
        for key,n in d.items():
            total+=n
            require(total<=CAP,"total")
            idx,t=divmod(key,V)
            if idx not in counts:
                counts[idx]=[0]*V
            counts[idx][t]+=n
    rows=tuple((*divmod(k,V),sum(y),tuple(y)) for k,y in sorted(counts.items()))
    require(not pending and valid(V,rows),"aggregate")
    return rows


def controlled(corpus,n,k):
    p,pieces=partition(corpus,n,k)
    raws=[packet(p,i,z) for i,z in enumerate(pieces)]
    rows=merge(p,raws)
    return p,rows,raws


if __name__=="__main__":
    # Accept one assigned slice of public triples, never a model or a test target.
    src=json.loads(sys.stdin.buffer.read())
    p=Plan(src["scope"],tuple(src["counts"]),src["rows"])
    raw=packet(p,src["node"],src["events"])
    with Path(sys.argv[1]).open("xb") as f:
        f.write(raw)
    print(sha256(raw).hexdigest(),len(raw))
