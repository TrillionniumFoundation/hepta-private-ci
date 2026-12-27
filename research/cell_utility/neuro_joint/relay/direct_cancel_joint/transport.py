"""Preserve the predecessor's all-candidate wire image for root assignment."""
from collections import Counter
from random import Random
from ..direct_cancel_match.wire import upload,decode,REPLY
from ..direct_repeated.study import check
from .schedule import allocate


def exchange(method,keys,owners,seed,seq,fetch):
    check(method in ("local","global") and set(owners)==set(keys),"mode")
    groups = [[i for i in sorted(keys) if owners[i]==c] for c in range(8)]
    check(sum(map(len,groups))==len(keys),"partition")
    roster,by = {},{}
    stats = Counter(upload=0,reply=0,ack=0,packets=0,exposed=0,calls=0)
    for c,ids in enumerate(groups):
        rows = tuple(keys[i] for i in ids)
        if c and method=="global":
            request = upload(seq,rows,True)
            data = decode(request,seq,True)
            check(data==rows,"decoded")
            stats["upload"] += len(request)
            stats["exposed"] += sum(map(len,data))
        else:
            data = rows
        for j,row in enumerate(data):
            roster[c,j] = row
            by[c,j] = ids[j]
    orders = [roster] if method=="global" else [{k:v for k,v in roster.items() if k[0]==c} for c in range(8)]
    outcomes,laws = {},[]
    for cell,part in enumerate(orders):
        rng = Random(seed if method=="global" else seed*8+cell)
        selected,components,cost = allocate(part,rng)
        stats.update(cost)
        stored = {}
        for k,x in selected.items():
            if x not in stored:
                stored[x] = fetch(x)
            outcomes[k] = (x,stored[x])
        stats["calls"] += len(stored)
        for refs,table in components:
            laws.append((tuple(by[r] for r in refs),table))
    delivered = {}
    for c,ids in enumerate(groups):
        if c and method=="global":
            out = bytearray(REPLY.pack(seq))
            for j in range(len(ids)):
                x,v = outcomes[c,j]
                out.extend([roster[c,j].index(x),v])
            stats["reply"] += len(out)
            payload = out[REPLY.size:]
            check(REPLY.unpack_from(out)==(seq,) and len(payload)==2*len(ids),"response")
            for j,i in enumerate(ids):
                delivered[i] = keys[i][payload[2*j]],payload[2*j+1]
                check(delivered[i]==outcomes[c,j],"delivered")
            ack = REPLY.pack(seq)
            check(REPLY.unpack(ack)==(seq,),"receipt")
            stats["ack"] += len(ack)
            stats["packets"] += 3
        else:
            for j,i in enumerate(ids):
                delivered[i] = outcomes[c,j]
    stats["bytes"] = stats["upload"]+stats["reply"]+stats["ack"]
    check(set(delivered)==set(keys),"complete")
    return delivered,laws,stats
