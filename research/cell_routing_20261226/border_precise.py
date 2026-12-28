"""Signed integer border update. Each scalar denotes its integer value times 2**-26."""
from dataclasses import dataclass
from struct import pack,unpack

import numpy as np

from native_entry import WordMachine

Q=1<<26


def divide(z,n):
    # Nearest with an exact half rounded away from zero.
    if n<=0:
        raise ValueError("positive denominator required")
    return (1 if z>=0 else -1)*((abs(z)+n//2)//n)


class Fast22(WordMachine):
    image="a63c1f36f4cab120b16ef74e3da00d264f74e63b76fcde6b0aa00a90d199e41f"


class Fast26(WordMachine):
    image="cc08478791c47ee777217eeaee6e49d53261b6ebc479337ce042afa211151596"


class Fixed(WordMachine):
    image="bc98d001b64999a041aa274b578de2195848b957edd905f46abe1ac75040c0b0"


@dataclass(frozen=True)
class Frame:
    d:int
    k:int
    t:int
    c:tuple
    b:tuple
    rows:tuple

    def input(self):
        seq=(self.t,*self.c,*self.b,*(a for row in self.rows for a in row))
        return pack(f"<QQ{len(seq)}q",self.d,self.k,*seq)

    def capacities(self):
        total=(self.d+1)*(self.d+1+self.k)
        return 8*total,8*(total+self.d)

    def parse(self,raw):
        return np.frombuffer(raw,dtype="<i8").reshape((self.d+1,-1)).astype(np.float64)/Q

    @classmethod
    def decode(cls,data):
        d,k=unpack("<QQ",data[:16])
        v=unpack(f"<{(len(data)-16)//8}q",data[16:])
        width=d+k
        return cls(d,k,v[0],v[1:1+d],v[1+d:1+width],
                   tuple(v[j:j+width] for j in range(1+width,len(v),width)))


def scalar(f):
    d,k=f.d,f.k
    if not (1<=d<=24 and 1<=k<=16):
        return 2,None
    if (abs(f.t)>256*Q or sum(map(abs,f.c))>256*Q or max(map(abs,f.b))>128*Q or
            any(abs(x)>2*Q for r in f.rows for x in r)):
        return 2,None
    def dot(j):
        return divide(sum(f.c[i]*f.rows[i][j] for i in range(d)),Q)

    u=[dot(k+j) for j in range(d)]
    if max(map(abs,u))>2*Q:
        return 3,None
    h=f.t-divide(sum(x*y for x,y in zip(f.c,u,strict=True)),Q)
    if not 3*Q//4<=h<=256*Q:
        return 3,None
    z=[f.b[i]-dot(i) for i in range(k)]+[-v for v in u]+[Q]
    last=[divide(x*Q,h) for x in z]
    result=[]
    for i in range(d):
        col=[]
        for j,x in enumerate(f.rows[i]):
            if j>=k and x!=f.rows[j-k][k+i]:
                return 2,None
            a,b=max(i+k,j)-k,min(i+k,j)
            col.append(x-divide(u[a]*last[b],Q))
        result.extend(col+[last[k+i]])
    result.extend(last)
    if any(abs(x)>2*Q for x in result):
        return 3,None
    return 0,pack(f"<{len(result)}q",*result)


def encode(x,z,y,old):
    # Boundary rounding to even. All subsequent operations are integer.
    d,k=old.shape[0],y.shape[1]
    if not (1<=d<=24 and 1<=k<=16 and old.shape==(d,d+k)
            and x.shape==(len(z),d) and y.shape[0]==len(z)):
        raise ValueError("matrix dimensions")
    a=np.empty(1+(d+1)*(d+k),dtype=np.float64)
    a[0]=float(z@z+1)
    a[1:d+1]=x.T@z
    a[1+d:1+d+k]=z@y
    a[1+d+k:]=old.ravel()
    if not np.isfinite(a).all() or np.max(np.abs(a))>512:
        raise ValueError("frame range")
    np.multiply(a,Q,out=a)
    np.rint(a,out=a)
    return pack("<QQ",d,k)+a.astype("<i8").tobytes()


def step(x,z,y,old,tool,inspect=False):
    raw=encode(x,z,y,old)
    d,k=x.shape[1],y.shape[1]
    n=8*(d+1)*(d+k+1)
    code,data=tool.invoke(raw,n,n+8*d)
    if inspect and (code,data)!=scalar(Frame.decode(raw)):
        raise ArithmeticError("integer reference")
    if code:
        raise ArithmeticError(f"rejected with {code}")
    return np.frombuffer(data,dtype="<i8").reshape((d+1,d+k+1)).astype(np.float64)/Q
