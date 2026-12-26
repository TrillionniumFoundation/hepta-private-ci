"""Lossless low-radix-first coding of a binary design and label's second moments."""
from itertools import combinations

import numpy as np

from ..direct_bids.bids import BASE,MAXIMUM,open_bid,read
from ..direct_history.wire import RAW,ZIPPED,encode
from ..direct_lexical.wire import attach,restore,separate,width
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER


PAIR,TRIANGLE,SCHEMA = 104,105,106
OP = dict(pair=PAIR,triangle=TRIANGLE,schema=SCHEMA)
METHODS = ("legacy",*OP,"best")
INDICES = tuple(range(1,18))   # y is column 17, index 0 holds sample count
POSITIONS = [(i,j) for i in range(17) for j in range(i,17)]+[(i,17) for i in range(17)]
LIMIT = 156
TAIL = width(4)


def implications():
    # transfer_domain/freeze.py, features(), 1-based with binary action indicators.
    edges = {(3,14),(4,3),(5,3),(5,15),(6,10),(7,10),(7,14),(8,11),(8,14),
             (10,9),(11,10),(12,11),(13,12),(15,14),(16,15),(14,9),(15,10),(16,11)}
    for k in INDICES:
        edges |= {(i,j) for i,j in combinations(INDICES,2) if (i,k) in edges and (k,j) in edges}
        edges |= {(j,i) for i,j in combinations(INDICES,2) if (j,k) in edges and (k,i) in edges}
    return edges


SUBSET = implications()


def matrix(state,n):
    check(state.shape==(170,) and state.dtype==np.dtype("<i8") and state[0]==n and
          np.all((state>=0)&(state<=n)),"state")
    z = [[0]*18 for _ in range(18)]
    for (i,j),v in zip(POSITIONS,state.tolist(),strict=True):
        z[i][j] = z[j][i] = v
    check(all(z[i][i]==z[0][i] for i in range(17)),"binary diagonal")
    return z


def supported(z):
    m = z[0]
    return (m[2]+m[9]==m[0] and z[2][9]==0
            and all(z[i][j]==m[i] for i,j in SUBSET)
            and all(z[2][i]==0 for i in INDICES if (i,9) in SUBSET))


def bounds(z,i,j,earlier,kind):
    m = z[0]
    n,a,b = m[0],m[i],m[j]
    low,high = max(0,a+b-n),min(a,b)
    if kind==SCHEMA:
        if (i,j) in SUBSET:
            low = high = a
        elif (j,i) in SUBSET:
            low = high = b
        elif (i==2 and (j==9 or (j,9) in SUBSET)) or (j==2 and (i==9 or (i,9) in SUBSET)):
            low = high = 0
        check(max(0,a+b-n)<=low<=high<=min(a,b),"schema bounds")
    if kind!=PAIR:
        for k in earlier:
            if low>=high:
                break
            c,d,e = m[k],z[i][k],z[j][k]
            low = max(low,max(0,d+e-c)+max(0,a-d+b-e-(n-c)))
            high = min(high,min(d,e)+min(a-d,b-e))
    return low,high


def radix(n,kind,*,state=None,raw=None):
    check(1<=n<=512 and kind in OP.values() and (state is None)!=(raw is None),"radix")
    writing = state is not None
    if writing:
        z = matrix(state,n)
        if kind==SCHEMA and not supported(z):
            return None
        code,place = 0,1
    else:
        check(1<=len(raw)<=LIMIT and (len(raw)==1 or raw[-1]!=0),"non-minimal length")
        code = int.from_bytes(raw,"little")
        z = [[0]*18 for _ in range(18)]
        z[0][0] = n

    def take(i,j,low,high):
        nonlocal code,place
        check(low<=high,"empty interval")
        size = high-low+1
        if writing:
            check(low<=z[i][j]<=high,"infeasible count")
            code += (z[i][j]-low)*place
            place *= size
        else:
            code,value = divmod(code,size)
            z[i][j] = z[j][i] = low+value

    for j in INDICES:
        take(0,j,0,n)
        z[j][j] = z[0][j]
    order = sorted(INDICES,key=lambda i:(-min(z[0][i],n-z[0][i]),i))
    for t,i in enumerate(order):
        earlier = order[:t]
        for j in order[t+1:]:
            take(i,j,*bounds(z,i,j,earlier,kind))
    if writing:
        length = max(1,(code.bit_length()+7)//8)
        check(code<place and length<=LIMIT,"code width")
        return code.to_bytes(length,"little")
    check(not code and (kind!=SCHEMA or supported(z)),"trailing quotient or schema")
    return np.fromiter((z[i][j] for i,j in POSITIONS),dtype="<i8",count=170)


def send(method,node,seq,state,credit,signal):
    check(method in METHODS and 1<=node<=7 and BASE<=credit<1<<32 and len(signal)==TAIL,"packet")
    n = int(state[0])
    if method=="legacy":
        blob = attach(encode(state,n,node,seq)[0],signal,node,seq,4)
        return open_bid("replaced",node,seq,credit,len(blob),blob)
    if method=="best":
        return min((send(k,node,seq,state,credit,signal) for k in METHODS[:-1]),key=len)
    kind = OP[method]
    value = radix(n,kind,state=state)
    if value is None:
        return send("triangle",node,seq,state,credit,signal)
    return frame(kind,node,n,COUNT.pack(credit)+value+signal,bits=4,seq=seq)


def receive(blob,node,seq):
    check(BASE+TAIL<len(blob)<=MAXIMUM and 1<=node<=7,"frame length")
    _,_,_,kind,_,n,_ = HEADER.unpack_from(blob)
    if kind in (RAW,ZIPPED):
        term = read("replaced",node,seq,blob)
        state,signal = separate(term.summary,node,seq,17,4)
        return term.credit,state,signal
    check(1<=n<=512 and kind in OP.values(),"opcode")
    raw = body(blob,kind,node,n,bits=4,seq=seq)
    credit, = COUNT.unpack_from(raw)
    check(credit>=BASE,"minimum credit")
    state = radix(n,kind,raw=raw[COUNT.size:-TAIL])
    return credit,state,restore(raw[-TAIL:],4)
