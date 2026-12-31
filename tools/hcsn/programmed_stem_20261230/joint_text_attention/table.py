from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

from books import np,sha,require
from enclose import F,affine,exact
def boxes(p,delta):
    lo,hi=exact(p,delta)["extrema"]
    for n in range(1,9):
        ids=np.arange(1<<n)
        a=np.repeat(np.array([lo,hi] if n==8 else [.5,.5],"f4")[:,None],len(ids),axis=1)
        signs=np.array([-delta,delta],"f4")[:,None]
        for j in reversed(range(n)):
            a=affine(a,(ids>>j)&1,p)+signs
        require(a.dtype==F and F(.4)<=a.min() and a.max()<=F(.64))
        yield n,a

def build(p,b,delta=0):
    size=1<<b
    scale=F(size*4)
    rom=bytearray(size);used=bytearray(size)
    first=None
    for n,a in boxes(p,delta):
        ids=((a-F(.3984375))*scale).astype("i4")
        mask=(1<<n)-1
        for code,(l,h) in enumerate(ids.T.tolist()):
            require(0<=l<=h<size)
            for t in range(l,h+1):
                if (rom[t]^code)&used[t]&mask:
                    if first is None:first=[t,rom[t],used[t],code,n]
                    return None,first
                rom[t]|=code
                used[t]|=mask
    return bytes(rom),dict(bytes=size,reachable_cover=sum(bool(x) for x in used),sha=sha(rom))

def witness(p,b,delta):
    # Independent actual endpoint paths. Never claim an interior bin
    # collision alone proves a contradiction.
    prefix=exact(p,delta)["prefix"]
    scale=F(4<<b)
    tails={}
    for n in range(1,9):
        for side in (0,1):
            a=np.full(1<<n,.5,"f4")
            z=F((side*2-1)*delta)
            ids=np.arange(1<<n)
            for _ in range(prefix if n==8 else 0):a=affine(a,side,p)+z
            for j in reversed(range(n)):a=affine(a,(ids>>j)&1,p)+z
            q=((a-F(.3984375))*scale).astype("i4")
            for v,t in enumerate(q.tolist()):
                old=tails.get(t)
                item=[n,side,v,float(a[v])]
                if old and (old[2]^v)&((1<<min(old[0],n))-1):
                    return dict(prefix=prefix,bits=b,bin=t,paths=[old,item])
                tails[t]=item
    return None

def sweep(p):
    result={}
    for delta in (0.,1e-5,2e-5):
        out={}
        for bits in range(1,17):
            rom,info=build(p,bits,delta)
            out[bits]=info
            if rom is not None:break
        require(rom is not None)
        conflict=witness(p,bits-1,delta)
        require(conflict is not None)
        result[str(delta)]=dict(bins=out,conflict=conflict)
    return result
