"""Packed little-endian direct weights for progression rows and Pascal products."""
if __package__:
    from .exact import Y,mono,poly,plus,mul,power,need
else:
    from exact import Y,mono,poly,plus,mul,power,need

LAST=64
BIN=32
AP_WIDTH=37
BASE=AP_WIDTH*LAST
START=tuple(BASE+sum((i//2+1)*max(1,i) for i in range(n)) for n in range(BIN+2))
NBITS=START[-1]
SIZE=(NBITS+7)//8
assert NBITS==8489 and SIZE==1062


def image():
    total=0
    cursor=0
    def write(v,width):
        nonlocal total,cursor
        need(0<=v<(1<<width))
        total|=v<<cursor
        cursor+=width
    acc=0
    for n in range(1,LAST+1):
        acc+=n-1
        for v,bits in [(1,1),(n-1,6),(n,7),(acc,11),(n-1,6),(n-1,6)]:write(v,bits)
    row=[1]
    for n in range(BIN+1):
        need(cursor==START[n])
        for i in range(n//2+1):write(row[i],max(1,n))
        row=[a+b for a,b in zip([0]+row,row+[0])]
    need(cursor==NBITS)
    return total.to_bytes(SIZE,"little")


class Bank:
    def __init__(self,payload=None):
        self.w=None
        self.access=set()
        if payload is not None:
            need(type(payload) is bytes and len(payload)==SIZE,"field_size")
            self.w=int.from_bytes(payload,"little")
            need(not self.w>>NBITS,"tail")
    def get(self,offset,width):
        need(0<=offset<offset+width<=NBITS)
        self.access.add((offset,width))
        return (self.w>>offset)&((1<<width)-1)
    def entry(self,gp,prefix,n):
        need(type(n) is int and 1<=n<=(LAST if gp else LAST*LAST),"index_limit")
        if self.w is not None and n>LAST:
            q,r=divmod(n,LAST)
            if not prefix:
                return plus(self.entry(False,False,r or LAST),Y,(q-1+bool(r))*LAST)
            total=plus({},self.entry(False,True,LAST),q)
            total=plus(total,Y,LAST*LAST*q*(q-1)//2)
            if r:total=plus(plus(total,self.entry(False,True,r)),Y,r*q*LAST)
            return total
        if self.w is None:
            if gp:
                lo=0 if prefix else n-1
                return poly({(1,k,0):1 for k in range(lo,n)})
            return plus(mono(x=1,w=n if prefix else 1), mono(y=1,w=(n-1)*(n if prefix else 2)//2))
        start=(n-1)*AP_WIDTH
        if gp:
            hi=self.get(start+(31 if prefix else 25),6)
            return poly({(1,j,0):1 for j in range(0 if prefix else hi,hi+1)})
        u,v=(self.get(start+7,7),self.get(start+14,11)) if prefix else (self.get(start,1),self.get(start+1,6))
        return plus(mono(x=1,w=u),mono(y=1,w=v))
    def raise_to(self,p,n):
        if self.w is None or not (2<=n<=BIN and len(p)==2):return power(p,n)
        u,v=({k:w} for k,w in p.items())
        out={}
        for i in range(n+1):
            c=self.get(START[n]+min(i,n-i)*n,n)
            value=mul(power(u,i),power(v,n-i))
            out=plus(out,value,c)
        return out
