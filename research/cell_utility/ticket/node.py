"""Stateless reference peer. Only public, already-encoded demonstration features."""
from hashlib import sha256
from time import perf_counter_ns,process_time_ns
import base64
import json
import sys
import struct
import zlib

D=49
K=10
Q=4096
U=2**24
TRI=D*(D+1)//2
SIZE=TRI+D*K
MODES=("prior","local","ring","full","omit")
FMT=f"<{SIZE}q"
TRAIN="<49hB"
QUERY="<49h"


def need(ok):
    if not ok:
        raise ValueError("bad source, packet or arithmetic")


def digest(x):
    return sha256(x).hexdigest()


def wrap(x):
    return base64.b64encode(zlib.compress(x,6)).decode("ascii")


def unwrap(x):
    return zlib.decompress(base64.b64decode(x,validate=True))


def envelope(name,data):
    return dict(id=name,sha=digest(name.encode()+b"\0"+data),data=wrap(data))


def extract(p,name):
    raw=unwrap(p["data"])
    need(p["id"]==name and p["sha"]==digest(name.encode()+b"\0"+raw))
    return raw


def features(row):
    need(len(row)==D and row[-1]==Q and min(row)>=-Q and max(row)<=Q)


def partial(raw):
    g=[[0]*(D-i) for i in range(D)]
    c=[[0]*K for _ in range(D)]
    n=0
    for row in struct.iter_unpack(TRAIN,raw):
        x=row[:-1]
        y=row[-1]
        features(x)
        need(0<=y<K)
        for i,v in enumerate(x):
            c[i][y]+=v
            target=g[i]
            for j,t in enumerate(x[i:]):
                target[j]+=v*t
        n+=1
    need(0<n<=16384)
    a=tuple(v for i in range(D) for v in g[i]+c[i])
    return pack(a)


def pack(a):
    return struct.pack(FMT,*a)


def unpack(raw):
    a=struct.unpack(FMT,raw)
    check(a)
    return a


def split(a):
    g=[[0]*D for _ in range(D)]
    c=[]
    k=0
    for i in range(D):
        for j in range(i,D):
            g[i][j]=g[j][i]=a[k]
            k+=1
        c.append(a[k:k+K])
        k+=K
    need(k==len(a))
    return g,c


def check(a):
    g,c=split(a)
    n,rem=divmod(g[-1][-1],Q**2)
    need(rem==0 and 0<n<=2**26)
    need(min(c[-1])>=0 and all(x%Q==0 for x in c[-1]))
    for i in range(D):
        need(g[i][i]>=0 and max(map(abs,g[i]))<=n*Q**2)
        need(max(map(abs,c[i]))<=n*Q and g[i][-1]==Q*sum(c[i]))
    return n


def add(parts):
    return tuple(map(sum,zip(*parts,strict=True)))


def nearest(v,d):
    q,r=divmod(v,d)
    return q+int(2*r>d or (2*r==d and q%2==1))


def solve(a):
    check(a)
    g,c=split(a)
    for j in range(D):
        if j<D-1:
            g[j][j]+=64*Q*Q
        g[j].extend(Q*v for v in c[j])
    prev=1
    for k in range(D-1):
        pivot=g[k][k]
        need(pivot>0)
        for i in range(k+1,D):
            x=g[i][k]
            for j in range(k+1,D+K):
                g[i][j],rem=divmod(g[i][j]*pivot-x*g[k][j],prev)
                need(rem==0)
            g[i][k]=0
        prev=pivot
    den=g[-1][D-1]
    need(den>0)
    w=[[0]*K for i in range(D)]
    for i in reversed(range(D)):
        for j in range(K):
            t=g[i][D+j]*den-sum(g[i][h]*w[h][j] for h in range(i+1,D))
            w[i][j],rem=divmod(t,g[i][i])
            need(rem==0)
    return tuple(tuple(nearest(U*w[i][j],den) for i in range(D)) for j in range(K))


def hash_head(w):
    return digest(struct.pack("<490q",*(v for row in w for v in row)))


def action(w,x):
    # max returns the first label on a tie
    return max(range(K),key=lambda j:sum(a*b for a,b in zip(w[j],x,strict=True)))


def models(i,packets):
    want=["prior"]+[f"cell{j}" for j in range(5)]
    need([q["id"] for q in packets]==want)
    root,*local=[unpack(extract(q,k)) for q,k in zip(packets,want,strict=True)]
    body=add([root]+local)
    minus=tuple(x-y for x,y in zip(body,local[i],strict=True))
    need(minus==add([root]+local[:i]+local[i+1:]))
    need(add([minus,local[i]])==body)
    stats=[root,add([root,local[i]]),add([root,local[i],local[(i-1)%5]]),body,minus]
    return [solve(x) for x in stats]


def handle(req):
    name=req["name"]
    i=req["node"]
    kind=req["kind"]
    need(i in range(5))
    if kind=="source":
        data=extract(req["job"],name)
        n=len(data)//struct.calcsize(TRAIN)
        raw=partial(data)
        need(check(unpack(raw))==n)
        return dict(name=name,moment=envelope(name,raw),rows=n)
    need(kind in ("heads","consume"))
    packets=req["parts"]
    ws=models(i,packets)
    roots=list(map(hash_head,ws))
    if kind=="heads":
        try:
            models(i,packets+[packets[-1]])
        except ValueError:
            pass
        else:
            raise AssertionError("duplicate admitted")
        return dict(name=name,roots=roots,duplicate_refused=True)
    need(req["expected"]==roots)
    data=extract(req["job"],name)
    result=bytearray()
    for x in struct.iter_unpack(QUERY,data):
        features(x)
        result.extend(action(w,x) for w in ws)
    need(len(result)>0)
    return dict(name=name,roots=roots,rows=len(result)//len(ws),actions=envelope(name,bytes(result)))


def invoke(v):
    a,b=perf_counter_ns(),process_time_ns()
    result=handle(v)
    t=[perf_counter_ns()-a,process_time_ns()-b]
    return dict(result=result,ns=t,python=sys.version.split()[0])
