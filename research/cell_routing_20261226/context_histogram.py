"""Canonical rows and a scalar oracle for one weighted native sweep."""
from dataclasses import dataclass
import ctypes as ct
from struct import pack

from context_edit import Edit,RIDGE,components
from context_reference import scores
from massive_panel import require
from native_entry import WordMachine

CAP=(1<<32)-1


def pack_counts(v,examples):
    rows={}
    require(type(v) is int and 2<=v<=64,"vocabulary")
    for a,b,t in examples:
        require(all(type(i) is int and 0<=i<v for i in (a,b,t)),"symbol")
        key=(a,b)
        if key not in rows:
            rows[key]=[0]*v
        rows[key][t]+=1
    return tuple((a,b,sum(r),tuple(r)) for (a,b),r in sorted(rows.items()))


def valid(v,rows):
    if not 2<=v<=64 or len(rows)>v*v:
        return False
    count=0
    last=(-1,-1)
    for a,b,n,y in rows:
        if (not all(type(x) is int for x in (a,b,n,*y)) or
            min(a,b)<0 or max(a,b)>=v or (a,b)<=last or len(y)!=v
            or min(y)<0 or sum(y)!=n or n<1 or count+n>CAP):
            return False
        last=a,b
        count+=n
    return True


@dataclass(frozen=True)
class Histogram(Edit):
    def input(self):
        head=pack("<5Q",self.v,self.d,len(self.lessons),self.steps,256*self.prompt[0]+self.prompt[1])
        weights=pack(f"<{len(self.weights)}d",*self.weights)
        return head+weights+b"".join(pack(f"<{2+len(y)}Q",256*a+b,n,*y)
                                     for a,b,n,y in self.lessons)


class NativeHistogram(WordMachine):
    image="b0bd7ae0e49038ffdae67a9cc60c45f01fcb2af939222ed60f0bd323c6da41af"

    def invoke(self,data,output,scratch,expected=None):
        require(0<=output<=1<<17 and 0<=scratch<=3<<20 and len(data)<=3<<20,"capacity")
        src=ct.create_string_buffer(data+b"\x89"*16)
        dst=ct.create_string_buffer(b"\x68"*(output+16))
        work=ct.create_string_buffer(b"\xcd"*(scratch+16))
        code=self.run(src,len(data),dst,output,work,scratch)
        size=0 if code else output if expected is None else expected
        require(code in (0,1,2,3) and src.raw==data+b"\x89"*16+b"\0" and
                dst.raw[size:]==b"\x68"*(output+16-size)+b"\0" and
                work[scratch:]==b"\xcd"*16+b"\0","native boundary")
        return (code,None) if code else (0,dst.raw[:size])


def reference(f):
    v,d,rows=f.v,f.d,f.lessons
    w=list(f.weights)
    if not (2<=v<=64 and 1<=d<=16 and 0<=f.steps<=1024 and len(rows)<=4096 and
            min(f.prompt)>=0 and max(f.prompt)<v):
        return 2,None
    if len(w)!=3*v*d or v*d*(len(rows)+f.steps)>2097152:
        return 1,None
    if not (all(abs(i)<=4 for i in w) and valid(v,rows)):
        return 2,None
    residual=[[m-n*s for m,s in zip(y,scores(w,v,d,a,b),strict=True)] for a,b,n,y in rows]
    for j in range(d) if rows else ():
        for bank in (0,2,1):
            num=[0.]*v
            den=[0.]*v
            features=[]
            for pos,(a,b,n,y) in enumerate(rows):
                for t in range(v):
                    key,h=components(w,v,d,a,b,t,j,bank)
                    num[key]+=h*residual[pos][t]
                    den[key]+=(h*h)*n
                    features.append((key,h,n))
            delta=[]
            for i in range(v):
                k=(bank*v+i)*d+j
                old=w[k]
                w[k]=max(-4.,min(4.,old+num[i]/(RIDGE+den[i])))
                delta.append(w[k]-old)
            for pos,(key,h,n) in enumerate(features):
                i,t=divmod(pos,v)
                residual[i][t]-=(h*delta[key])*n
    a,b=f.prompt
    tokens=[]
    for _ in range(f.steps):
        x=scores(w,v,d,a,b)
        a,b=b,max(range(v),key=x.__getitem__)
        tokens.append(b)
    return 0,pack(f"<{len(w)}d{f.steps}Q",*w,*tokens)
