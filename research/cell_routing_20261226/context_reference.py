"""Independent simultaneous-gradient reference and the two-position wire format."""
from dataclasses import dataclass
from math import isfinite
from struct import pack, unpack
from random import Random

from native_reference import RATE


@dataclass(frozen=True)
class Context:
    v: int
    d: int
    weights: tuple
    lessons: tuple = ()
    steps: int = 0
    prompt: tuple = (0,0)

    def input(self):
        p,q = self.prompt
        data = pack("<5Q",self.v,self.d,len(self.lessons),self.steps,256*p+q)
        data += pack(f"<{len(self.weights)}d",*self.weights)
        return data+b"".join(pack("<2Q",256*a+b,c) for a,b,c in self.lessons)

    def capacities(self):
        size=24*self.v*self.d+8*self.steps
        return size,size+8*self.d

    def parse(self,raw):
        k=3*self.v*self.d
        items=unpack(f"<{k}d{self.steps}Q",raw)
        return items[:k],items[k:]


def vector(w,v,d,p,q):
    return [w[p*d+j]*w[(2*v+q)*d+j] for j in range(d)]


def scores(w,v,d,p,q):
    z=vector(w,v,d,p,q)
    out=[]
    for k in range(v):
        y=0.
        for j in range(d):
            y += z[j]*w[(v+k)*d+j]
        out.append(y)
    return out


def gradient(w,v,d,p,q,label):
    g=[0.]*len(w)
    z=vector(w,v,d,p,q)
    dz=[0.]*d
    for k,y in enumerate(scores(w,v,d,p,q)):
        r=y+(-1. if k==label else 0.)
        for j in range(d):
            i=(v+k)*d+j
            g[i]=r*z[j]
            dz[j]+=r*w[i]
    for j,dj in enumerate(dz):
        left,right=p*d+j,(2*v+q)*d+j
        g[left]=dj*w[right]
        g[right]=dj*w[left]
    return g


def reference(frame,freeze=False):
    v,d=frame.v,frame.d
    n,t=len(frame.lessons),frame.steps
    if not (2<=v<=64 and 1<=d<=16 and n<=65536 and t<=1024 and max(frame.prompt)<v):
        return 2,None
    if v*d*(n+t)>2097152 or len(frame.weights)!=3*v*d:
        return 1,None
    w=list(frame.weights)
    if not all(abs(x)<=4 for x in w):
        return 2,None
    for p,q,label in frame.lessons:
        if max(p,q,label)>=v:
            return 2,None
        g=gradient(w,v,d,p,q,label)
        rows=[range(v*d,2*v*d)]
        if not freeze:
            rows += [range(p*d,(p+1)*d),range((2*v+q)*d,(2*v+q+1)*d)]
        for indices in rows:
            for i in indices:
                w[i]+=-RATE*g[i]
                if abs(w[i])>4:
                    return 3,None
    p,q=frame.prompt
    tokens=[]
    for _ in range(t):
        out=scores(w,v,d,p,q)
        p,q=q,max(range(v),key=out.__getitem__)
        tokens.append(q)
    return 0,pack(f"<{len(w)}d{t}Q",*w,*tokens)


def differential():
    rng=Random(52831143)
    peak=[0.]*3
    counts=[0]*3
    for v,d in ((2,1),(5,3),(8,8)):
        w=[rng.uniform(-.5,.5) for _ in range(3*v*d)]
        for p in range(v):
            q=(p+1)%v
            label=rng.randrange(v)
            def loss():
                each=[sum(w[p*d+j]*w[(2*v+q)*d+j]*w[(v+k)*d+j] for j in range(d))
                      for k in range(v)]
                return sum((r-(k==label))**2 for k,r in enumerate(each))/2
            for i,g in enumerate(gradient(w,v,d,p,q,label)):
                h=2.**-14
                old=w[i]
                w[i]=old+h
                a=loss()
                w[i]=old-h
                b=loss()
                w[i]=old
                error=abs((a-b)/(2*h)-g)
                if not isfinite(error) or error>=1.e-9:
                    raise ArithmeticError("gradient")
                block=i//(v*d)
                counts[block]+=1
                peak[block]=max(error,peak[block])
    return dict(max_abs_error=peak,coordinates=counts)


if __name__=="__main__":
    print(differential())
