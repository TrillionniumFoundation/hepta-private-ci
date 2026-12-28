"""One column of ridge feature expansion. The old moments must be genuine."""
from dataclasses import dataclass
from struct import pack,unpack

from native_entry import WordMachine

LIMIT=2.**24
LOW=2.**-128
PIVOT=2.**-16


@dataclass(frozen=True)
class Border:
    d:int
    k:int
    t:float
    c:tuple
    b:tuple
    rows:tuple

    def input(self):
        m=self.d+self.k
        data=(self.t,*self.c,*self.b,*(z for row in self.rows for z in row))
        return pack(f"<2Q{1+(self.d+1)*m}d",self.d,self.k,*data)

    def capacities(self):
        n=(self.d+1)*(self.k+self.d+1)
        return 8*n,8*(n+self.d)

    def parse(self,raw):
        w=self.d+self.k+1
        return tuple(unpack(f"<{w}d",raw[i*8*w:(i+1)*8*w]) for i in range(self.d+1))


class Extend(WordMachine):
    image="06ea2742eea71515acb167d7a7e5d1c6a41cd5fb6cc08ea778b65301cbb07564"


def valid(x):
    return x==0 or LOW<=abs(x)<=LIMIT


def reference(f):
    d,k=f.d,f.k
    if not (1<=d<=96 and 1<=k<=64):
        return 2,None
    if not all(valid(x) for row in (*f.rows,f.c,f.b,(f.t,)) for x in row):
        return 2,None

    def col(j):
        s=0.
        for i in range(d):
            s+=f.c[i]*f.rows[i][j]
        return s

    u=[col(k+i) for i in range(d)]
    gram=0.
    for i in range(d):
        gram+=u[i]*f.c[i]
    h=f.t-gram
    if not PIVOT<=h<=LIMIT:
        return 3,None
    tail=[(f.b[j]-col(j))/h for j in range(k)]+[-v/h for v in u]+[1./h]
    out=[]
    for i in range(d):
        for j in range(k+d):
            a,b=max(i+k,j)-k,min(i+k,j)
            old=f.rows[i][j]
            if pack("<d",old)!=pack("<d",f.rows[a][b]):
                return 2,None
            out.append(old-u[a]*tail[b])
        out.append(tail[k+i])
    out.extend(tail)
    if not all(valid(v) for v in out):
        return 3,None
    return 0,pack(f"<{len(out)}d",*out)
