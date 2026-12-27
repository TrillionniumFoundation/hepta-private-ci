"""One local participant. Synthetic fixture only. No I/O except the caller's frames."""
import base64
import json
import math
import struct
from hashlib import sha256
from time import perf_counter_ns
import zlib

HEADER = struct.Struct("<4sBBH32s")
ROW = struct.Struct("<BB89s")
BITS = 711
FIELD = 89


def need(ok,why):
    if not ok:
        raise ValueError(why)


def owner(i):
    return (i//16)%4


def validate(rows,members,active):
    need(0<members<16 and 0<=active<8 and len(rows)<=32*members.bit_count(),"scope")
    previous = -1
    for i,tag,x in rows:
        need(previous<i<128 and members&(1<<owner(i)),"order or owner")
        need(0<tag<128 and (tag>>4)&active==tag>>4 and tag>>4 and
             1<=(tag&15).bit_count()<=2,"admission")
        need(type(x) is int and 0<x<1<<BITS,"terms")
        previous = i


def envelope(rows,members,active,basis):
    validate(rows,members,active)
    need(len(basis)==32,"dictionary")
    wire = HEADER.pack(b"WTC1",members,active,len(rows),basis)
    wire += b"".join(ROW.pack(i,t,x.to_bytes(FIELD,"little")) for i,t,x in rows)
    return wire+sha256(wire).digest()


def parse(buf,members,active,basis):
    need(72<=len(buf)<=72+128*ROW.size,"length")
    magic,who,admitted,n,stamp = HEADER.unpack_from(buf)
    need((magic,who,admitted,stamp)==(b"WTC1",members,active,basis),"binding")
    need(len(buf)==72+ROW.size*n and sha256(buf[:-32]).digest()==buf[-32:],"extent")
    rows = [(i,t,int.from_bytes(s,"little")) for i,t,s in ROW.iter_unpack(buf[40:-32])]
    validate(rows,members,active)
    return rows


def merge(left,right,mask,other,active,basis):
    need(mask&other==0,"duplicate or overlapping owner")
    a = parse(left,mask,active,basis)
    b = parse(right,other,active,basis)
    return envelope(sorted(a+b),mask|other,active,basis)


def project(rows,active,limit=128):
    # Intersect, never restore missing support.
    return [(i,((t>>4)&active)*16+(t&15),x) for i,t,x in rows if i<limit and (t>>4)&active]


def shrink(wire,old,active,basis):
    need(active&old==active,"cannot widen")
    return envelope(project(parse(wire,15,old,basis),active),15,active,basis)


def kernel(x,y):
    n = x.bit_count()*y.bit_count()
    return 1.+16.*(x&y).bit_count()/math.sqrt(n) if n else 1.


def solve(rows):
    """Dual Cholesky with four right sides, ridge 4 includes the intercept."""
    n = len(rows)
    L = [[0.]*n for _ in range(n)]
    rhs = [[float((t>>c)&1) for c in range(4)] for _,t,_ in rows]
    for i,(_,_,x) in enumerate(rows):
        for j in range(i+1):
            v = kernel(x,rows[j][2])+4*(i==j)-math.fsum(L[i][k]*L[j][k] for k in range(j))
            L[i][j] = math.sqrt(v) if i==j else v/L[j][j]
        for c in range(4):
            rhs[i][c] = (rhs[i][c]-math.fsum(L[i][j]*rhs[j][c] for j in range(i)))/L[i][i]
    for i in reversed(range(n)):
        for c in range(4):
            rhs[i][c] = (rhs[i][c]-math.fsum(L[j][i]*rhs[j][c] for j in range(i+1,n)))/L[i][i]
    return rhs


def predict(rows,coef,queries):
    for q in queries:
        k = [kernel(q,x) for _,_,x in rows]
        yield [math.fsum(x*r[c] for x,r in zip(k,coef,strict=True)) for c in range(4)]


def decide(results):
    return bytes(sum(int(round(v*2**24)>=2**23)<<c for c,v in enumerate(row)) for row in results)


def evaluate(wire,basis,queries):
    rows = parse(wire,15,7,basis)
    results = {}
    clocks = {}
    for active in range(9):
        start = perf_counter_ns()
        if active==8:
            use = project(rows,7,64)
        else:
            changed = shrink(wire,7,active,basis)
            use = parse(changed,15,active,basis)
        prepared = perf_counter_ns()
        coef = solve(use)
        fit = perf_counter_ns()
        scores = list(predict(use,coef,queries))
        actions = decide(scores)
        clocks[active] = [prepared-start,fit-prepared,perf_counter_ns()-fit]
        results[active] = dict(n=len(use),digest=sha256(actions).hexdigest(),
                                ones=sum(a.bit_count() for a in actions))
    return results,clocks


def decode(x):
    return base64.b64decode(x,validate=True)


def dispatch(payload):
    i = payload["rank"]
    phase = payload["phase"]
    need(type(i) is int and 0<=i<4 and phase in (0,1,2),"participant")
    basis = bytes.fromhex(payload["basis"])
    if phase==0:
        a = zlib.decompress(decode(payload["own"]))
        rows = [(j,t,int.from_bytes(x,"little")) for j,t,x in ROW.iter_unpack(a)]
        buf = envelope(rows,1<<i,7,basis)
    else:
        own = 1<<i if phase==1 else (1<<i)|(1<<(i^1))
        peer = 1<<(i^1) if phase==1 else 15^own
        buf = merge(decode(payload["left"]),decode(payload["right"]),own,peer,7,basis)
    ret = dict(rank=i,phase=phase,bytes=len(buf),packet=sha256(buf).hexdigest())
    if phase<2:
        ret["send"] = base64.b64encode(buf).decode()
    else:
        q = zlib.decompress(decode(payload["queries"]))
        need(len(q)==FIELD*512,"query count")
        queries = [int.from_bytes(q[t:t+FIELD],"little") for t in range(0,len(q),FIELD)]
        need(all(x<1<<BITS for x in queries),"query bits")
        ret["results"],ret["ns"] = evaluate(buf,basis,queries)
    return ret
