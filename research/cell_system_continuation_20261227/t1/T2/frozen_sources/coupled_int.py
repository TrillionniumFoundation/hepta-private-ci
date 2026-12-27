"""HIA and independent integer recurrences for actions and delayed partial derivatives."""
import ctypes
from itertools import product

from evaluate import MAX,require
from replay import digest,same
from swap import Q

H = 128*Q
W = 4096
PIN = "41dfc3ffd6c011122662034d1f7a39030e9d16953a4d05cef32b6d064b279f2b"
DELAYS = (1,4)


def trunc(v,d):
    return (1 if v>=0 else -1)*(abs(v)//d)


def nearest(v,d):
    return (1 if v>=0 else -1)*((2*abs(v)+d-1)//(2*d))


def valid(args):
    x,y,u,d,a,b = args
    return (max(abs(x),abs(y))<=H and abs(u)<=4*Q and abs(d)<=8*Q
            and min(a,b)>=0 and a+b<=896)


def exact(x,y,u,d,a,b):
    return trunc(a*x+b*y+(1024-a-b)*u+1024*d,1024)


class Step:
    def __init__(self,path):
        same(digest(path),PIN,"native library")
        self.lib = ctypes.CDLL(str(path.resolve()))
        self.fn = self.lib.coupled_q24
        self.fn.argtypes,self.fn.restype = [ctypes.c_uint64]*6,ctypes.c_uint64
        self.calls=0

    def __call__(self,x,y,u,d,a,b):
        require(valid((x,y,u,d,a,b)),"domain")
        ans=self.fn(x+H,y+H,u+H,d+H,a,b)-H
        self.calls+=1
        same(ans,exact(x,y,u,d,a,b),"exact integer step")
        return ans

    def validate(self):
        n=0
        for args in product((-H,-H+1,-1,0,1,H-1,H),(-H,-1,0,1,H),
                            (-4*Q-1,-4*Q,0,4*Q,4*Q+1),(-8*Q-1,-8*Q,-1,0,1,8*Q,8*Q+1),
                            (0,1,448,895,896,897,MAX),(0,1,448,895,896,897,MAX)):
            x,y,u,d,a,b=args
            want=H+exact(*args) if valid(args) else MAX
            same(self.fn(x+H,y+H,u+H,d+H,a,b),want,"boundary")
            n+=1
        for pos in range(6):
            args=[H,H,H,H,0,0]
            args[pos]=MAX
            same(self.fn(*args),MAX,"overflow prevention")
            n+=1
        return n


def signal(seq,m,step=exact):
    a,b,c,d=m
    first=second=seq[0]
    traces=[(first,second)]
    for u in seq[1:]:
        first,second=step(first,second,u,0,a,b),step(first,second,u,0,c,d)
        traces.append((first,second))
    return traces


def jacobian(seq,m,x,step=exact,diagonal=False):
    a,b,c,d=m
    if diagonal:
        b=c=0
    prev=[(0,0)]*4
    out=[prev]
    for t in range(1,len(seq)):
        delta=[v-seq[t] for v in x[t-1]]
        prev=[(step(l,r,0,delta[k] if k<2 else 0,a,b),
               step(l,r,0,delta[k-2] if k>=2 else 0,c,d)) for k,(l,r) in enumerate(prev)]
        out.append(prev)
    return out


def heads(seq,x):
    result=[]
    for j,d in enumerate(DELAYS):
        rows=[(x[t][j]-seq[t],seq[t+d]-seq[t]) for t in range(len(seq)-d)]
        ss=sum(z*z for z,_ in rows)
        v=nearest(W*sum(z*r for z,r in rows),ss) if ss else 0
        result.append(min(2*W,max(-2*W,v)))
    return result


def residual(seq,x,w,j,t):
    return seq[t]+trunc(w[j]*(x[t][j]-seq[t]),W)-seq[t+DELAYS[j]]


def feedback(seq,x,jac,w,arm):
    # Common positive scale omitted. At arrival end, access only the origin's
    # recorded derivative, not the current derivative. Heads are held fixed.
    require(arm in ("full","local","broadcast","swapped"),"credit")
    result=[0]*4
    for end in range(1,len(seq)):
        for j,d in enumerate(DELAYS):
            t=end-d
            if t<0:
                continue
            weight=w[j]*residual(seq,x,w,j,t)*(len(seq)-DELAYS[1-j])
            for k,pair in enumerate(jac[t]):
                part = sum(pair) if arm=="broadcast" else 2*pair[1-j if arm=="swapped" else j]
                result[k]+=part*weight
    return result


def update(m,g,step):
    norm=max(map(abs,g))
    if not norm:
        return list(m)
    raw=[max(0,a*norm-b*step) for a,b in zip(m,g,strict=True)]
    result=[]
    for j in (0,2):
        row=raw[j:j+2]
        denominator=max(norm*896,sum(row))
        result.extend(v*896//denominator for v in row)
    return result
