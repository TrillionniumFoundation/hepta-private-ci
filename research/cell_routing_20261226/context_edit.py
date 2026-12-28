"""Reference sweep of proximal column edits on three learned position tables."""
import ctypes as ct
from dataclasses import dataclass
from math import fsum
from struct import pack

from context_reference import Context,scores
from native_entry import WordMachine

RIDGE=1/32
IMAGE="a5255dbc099ab3e7c13ff9d0f02bc65f12793f2cce567e620b55b3b5a5f2eb66"


@dataclass(frozen=True)
class Edit(Context):
    def capacities(self):
        out,scratch=super().capacities()
        return out,scratch+8*self.v*(len(self.lessons)+2)


class Editor(WordMachine):
    image=IMAGE

    def invoke(self,data,output,scratch,expected=None):
        if not (0<=output<=1<<17 and 0<=scratch<=17<<20 and len(data)<=2<<20):
            raise ValueError("frame size")
        src=ct.create_string_buffer(data+b"\x8d"*16)
        dst=ct.create_string_buffer(b"\x6e"*(output+16))
        work=ct.create_string_buffer(b"\xbe"*(scratch+16))
        code=self.run(src,len(data),dst,output,work,scratch)
        size=0 if code else output if expected is None else expected
        if (code not in (0,1,2,3) or src.raw!=data+b"\x8d"*16+b"\0" or
                dst.raw[size:]!=b"\x6e"*(output+16-size)+b"\0" or
                work[scratch:scratch+16]!=b"\xbe"*16):
            raise ArithmeticError("buffer boundary or exit code")
        return (code,None) if code else (0,dst.raw[:size])


def loss(frame,w):
    return fsum((v-(i==y))**2 for a,b,y in frame.lessons
                for i,v in enumerate(scores(w,frame.v,frame.d,a,b)))/2


def components(w,v,d,a,b,k,j,bank):
    x=a*d+j
    y=(v+k)*d+j
    z=(2*v+b)*d+j
    if bank==0:
        return a,w[z]*w[y]
    if bank==2:
        return b,w[x]*w[y]
    return k,w[x]*w[z]


def reference(f,trace=None):
    v,d,n,t=f.v,f.d,len(f.lessons),f.steps
    if not (2<=v<=64 and 1<=d<=16 and n<=65536 and t<=1024 and max(f.prompt)<v):
        return 2,None
    if v*d*(n+t)>2097152 or len(f.weights)!=3*v*d:
        return 1,None
    w=list(f.weights)
    if not all(abs(x)<=4 for x in w) or any(max(row)>=v for row in f.lessons):
        return 2,None
    residual=[[float(k==label)-s for k,s in enumerate(scores(w,v,d,a,b))]
              for a,b,label in f.lessons]
    for j in range(d) if n else ():
        for bank in (0,2,1):
            num=[0.]*v
            den=[0.]*v
            features=[]
            for r,(a,b,_) in enumerate(f.lessons):
                for k in range(v):
                    row,h=components(w,v,d,a,b,k,j,bank)
                    num[row]+=h*residual[r][k]
                    den[row]+=h*h
                    features.append((row,h))
            delta=[]
            for i in range(v):
                loc=(bank*v+i)*d+j
                old=w[loc]
                w[loc]=max(-4.,min(4.,old+num[i]/(RIDGE+den[i])))
                delta.append(w[loc]-old)
            for pos,(row,h) in enumerate(features):
                r,k=divmod(pos,v)
                residual[r][k]-=delta[row]*h
            if trace is not None:
                trace.append((tuple(w),tuple(num),tuple(den),tuple(delta)))
    a,b=f.prompt
    words=[]
    for _ in range(t):
        logits=scores(w,v,d,a,b)
        a,b=b,max(range(v),key=logits.__getitem__)
        words.append(b)
    return 0,pack(f"<{len(w)}d{len(words)}Q",*w,*words)
