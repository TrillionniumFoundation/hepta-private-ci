"""Sparse terminal state for one deployed pruning. No dense training tree is imported."""
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import HERE,read,write
from niche_native import Engine,P,BAD,parts

MAX = 1<<54
INF = MAX+1


def route(code):
    check(type(code)==int and 0<=code<96,"feature key")
    return code//4,24+code//2,72+code


def shape(k,j):
    check(0<=k<24 and 0<=j<5,"subtree")
    a = 24+2*k
    c = 72+4*k
    if j==0:
        return (k,)
    left = (c,c+1) if j in (3,4) else (a,)
    right = (c+2,c+3) if j in (2,4) else (a+1,)
    return left+right


def nodes(plan):
    check(len(plan)==24,"plan")
    return [v for h,j in enumerate(plan) for v in shape(h,j)]


def key(plan,code):
    h,j,k = route(code)
    choices = shape(h,plan[h])
    return h if h in choices else j if j in choices else k


class Reducer:
    def __init__(self,folder):
        so=Path(folder).resolve()/"niche_min.so"
        pin=read(HERE/"allocation_build.json")["modules"]["niche_min"]
        check(digest(so.read_bytes())==pin["shared_sha256"],"min-plus library")
        fn=ct.CDLL(str(so)).niche_min
        fn.argtypes=[ct.c_uint64]*3
        fn.restype=ct.c_uint64
        self.fn=fn
        self.n=0
        self.trace=sha256()

    def add(self,a,b,c):
        t=self.fn(a,b,c)
        check(t==min(a+b,c) and a+b<=MAX,"min-plus transition")
        self.trace.update(encode([a,b,c,t]))
        self.n+=1
        return t

    def report(self):
        return dict(calls=self.n,trace=self.trace.hexdigest())


def edges(folder):
    r=Reducer(folder)
    n=fails=0
    for a,b,c in product((0,1,P*P,MAX//2,MAX-1,MAX,INF,INF+1,BAD),repeat=3):
        ok=a+b<=MAX and c<=INF
        check(r.fn(a,b,c)==(min(a+b,c) if ok else BAD),"native min edge")
        n+=1
        fails+=int(not ok)
    return dict(checked=n,rejected=fails)


def deploy(plan,dense):
    ids=nodes(plan)
    return dict(plan=list(plan),words=[dense[k] for k in ids])


def apply(packet,codes,y,engine):
    plan=packet["plan"]
    ids=nodes(plan)
    compact=dict(zip(ids,packet["words"],strict=True))
    check(len(compact)==len(ids) and all(0<=parts(w)[1]<=parts(w)[0]<=65535 for w in compact.values()),
          "terminal counts")
    scores=[]
    check(y is None or len(y)==len(codes),"arrival shape")
    for i,x in enumerate(codes):
        k=key(plan,x)
        scores.append(engine.probability(compact[k]))
        if y is not None:
            compact[k]=engine.increment(compact[k],k,y[i])
    return scores,dict(plan=plan,words=[compact[k] for k in ids])


def child(task,niche,leaf,out):
    args=read(task)
    check(len(nodes(args["state"]["plan"]))==48 and
          set(args)=={"state","features","outcomes","offset","parent"},"child input")
    engine=Engine(niche,leaf)
    v,s=apply(args["state"],args["features"],args["outcomes"],engine)
    write(Path(out),dict(state=s,predictions=v,source=digest(encode(args)),calls=engine.audit()))


if __name__=="__main__":
    if len(sys.argv)==2:
        sys.stdout.buffer.write(encode(edges(sys.argv[1])))
    else:
        child(*sys.argv[1:])
