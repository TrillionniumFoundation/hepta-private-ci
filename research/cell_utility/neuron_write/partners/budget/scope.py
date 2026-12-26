"""Directory selection receives only a sender and that sender's query strings."""
from collections import Counter
from ...context.boundary import Clause
from ...directory.routing import Directory,encode,FIRST,FULL,request,resolve,serve,entry,EMPTY
from ...solve import need
from ..policy import SIZE,WIDTH,PEERS

NAMES = {FIRST:"first",FULL:"full"}
CAPS = (2,4,None)


def registry(cases,table,epoch):
    local = {i:(epoch+1,Clause(cases[i*WIDTH:i*WIDTH+WIDTH],table)) for i in range(SIZE)}
    dirs = {}
    for mode in NAMES:
        entries = [encode(mode,i,version,g) for i,(version,g) in local.items()]
        dirs[mode] = (Directory(mode,entries),sum(map(len,entries))*(SIZE-1))
    return local,dirs


def shortlist(caller,texts,directory):
    counts = Counter()
    plans = []
    for text in texts:
        peers = directory.peers(caller,text,directory.versions)
        plans.append(peers)
        counts.update(peers)
    rank = sorted(counts,key=lambda k:(-counts[k],k))
    need(set(rank)<=PEERS-{caller})
    return plans,{cap:frozenset(rank[:cap]) for cap in CAPS}


def lookup(local,caller,q,text,peers):
    wires = 0
    frames = []
    body = text.encode("utf8")
    plan = {i:local[i][0] for i in sorted(peers)}
    for i,version in plan.items():
        raw = request(q,caller,i,version,body)
        response = serve(raw,local)
        wires += len(raw)+len(response)
        frames.append(response)
    hits = resolve(q,caller,plan,frames)
    own = entry(local[caller][1],caller,text)
    if own!=EMPTY:
        hits[caller] = own
    return hits,wires
