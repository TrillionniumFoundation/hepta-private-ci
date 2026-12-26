"""Pure integer, local, task-delayed learning for one receiver. No library dependencies."""
from hashlib import sha256
import json
import struct

COUNT = 64
HEADER = struct.Struct("<4sIBB")
ITEM = struct.Struct("<BBBB")
NODES = range(4)


def need(v,key):
    if not v:
        raise ValueError(key)


def packed(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def probe(seed,domain,node,source,g,trial,step):
    # Position metadata schedule, with exact rejection of the 256th byte value.
    pre = packed([int(seed),domain,*map(int,(node,source,g,trial,step))])
    options = [i for i in NODES if i!=node]
    k = 0
    while True:
        for x in sha256(pre+k.to_bytes(4,"little")).digest():
            if x<255:
                return options[x%3]
        k += 1


def statistic():
    return [[[0,0] for _ in range(COUNT+1)] for _ in NODES]


def observe(block,key,other,delta):
    need(0<=key<COUNT and other in NODES and delta in (-1,0,1),"observation")
    for j in (key,COUNT):
        block[other][j][0] += 1
        block[other][j][1] += delta


def score(total,omit,j,k,global_only=False):
    n,s = total[j][COUNT]
    m,u = total[j][k]
    if omit is not None:
        a,b = omit[j][COUNT]
        n,s = n-a,s-b
        a,b = omit[j][k]
        m,u = m-a,u-b
    if global_only:
        return s,n+4
    return u*(n+4)+4*s,(n+4)*(m+4)


def partner(node,key,total,drop,global_only=False):
    winner = node
    num,den = 1,100
    for j in NODES:
        if j==node:
            continue
        a,b = score(total,None,j,key,global_only)
        for one in drop:
            x,y = score(total,one,j,key,global_only)
            if x*b<a*y:
                a,b = x,y
        if a*den>num*b:
            winner,num,den = j,a,b
    return winner


def train(node,observations,progress=False):
    need(node in NODES,"node")
    tables = {}
    for g,k,j,d in observations:
        need(g%4==node and j!=node,"ownership")
        if g not in tables:
            tables[g] = statistic()
        observe(tables[g],k,j,d)
    total = statistic()
    past = []
    curve = []
    for g,block in sorted(tables.items()):
        for j in NODES:
            for k in range(COUNT+1):
                v = total[j][k]
                v[0] += block[j][k][0]
                v[1] += block[j][k][1]
        past.append(block)
        if progress:
            curve.append([g,bytes(partner(node,k,total,past) for k in range(COUNT)).hex()])
    policy = {
        "safe":bytes(partner(node,k,total,past) for k in range(COUNT)),
        "context":bytes(partner(node,k,total,[]) for k in range(COUNT)),
        "fixed":bytes([partner(node,0,total,[],True)])*COUNT,
    }
    totals = [total[j][COUNT] for j in NODES]
    return policy,curve,totals


def encode(node,items):
    need(0<=node<4 and len(items)<=65536,"packet")
    return HEADER.pack(b"LNK1",len(items),node,1)+b"".join(ITEM.pack(g,k,j,d+1) for g,k,j,d in items)


def verify(raw):
    need(len(raw)>=HEADER.size,"truncated")
    magic,n,node,version = HEADER.unpack_from(raw)
    need(magic==b"LNK1" and version==1 and n<=65536 and len(raw)==HEADER.size+ITEM.size*n,"frame")
    observations = [(g,k,j,d-1) for g,k,j,d in ITEM.iter_unpack(raw[HEADER.size:])]
    policy,curve,totals = train(node,observations,True)
    return dict(node=node,rows=n,tables={k:v.hex() for k,v in policy.items()},curve=curve,totals=totals,
                input=sha256(raw).hexdigest())
