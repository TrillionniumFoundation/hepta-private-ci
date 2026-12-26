"""Independent canonical byte-prefix trees followed by the original support."""
from dataclasses import dataclass
from functools import cached_property
from io import BytesIO
from math import comb,prod
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_meter.codec import BASE,SUPPORT,SLOTS,exact

M = 65536
CAP = (255-BASE)*256**31


def budget(width,count,wide):
    return sum(comb(SLOTS,m)*(count**m*256**(32-m*width)+
               int(wide)*(M**m-count**m)*256**(32-4*m)) for m in range(1,9))


def indices(n,v):
    high = SLOTS
    result = []
    for j in range(n,0,-1):
        lo = j-1
        while lo+1<high:
            mid = (lo+high)//2
            if comb(mid,j)<=v:
                lo = mid
            else:
                high = mid
        result.append(lo)
        v -= comb(lo,j)
        high = lo
    check(v==0,"unrank")
    return result[::-1]


def digits(v,radices):
    result = []
    for r in reversed(radices):
        v,x = divmod(v,r)
        result.append(x)
    check(not v,"digits")
    return result[::-1]


def number(items,radices):
    rank = 0
    for x,r in zip(items,radices,strict=True):
        check(0<=x<r,"digit")
        rank = rank*r+x
    return rank


@dataclass(frozen=True)
class Codec:
    width: int
    count: int
    wide: bool = False
    step: int = 0

    @property
    def debit(self):
        return 4 if self.wide else self.width

    @cached_property
    def tree(self):
        b = self.count
        check(budget(self.width,b,self.wide)<=CAP<budget(self.width,b+1,self.wide),"sharp bound")
        check(not (self.step and self.wide) and b*4*max(1,self.step)<M,"prices")
        order = sorted((w*m,m,w) for w in ([self.width,4] if self.wide else [self.width])
                       for m in range(1,9))
        nodes = {}
        start = BASE*256**31
        for depth,m,w in order:
            unit = 256**(32-depth)
            size = b**m if w==self.width else M**m-b**m
            lo,residue = divmod(start,unit)
            check(not residue,"whole subtrees")
            end = lo+comb(SLOTS,m)*size
            nodes[m,w] = (depth,lo,end,size)
            start = end*unit
        check(start == BASE*256**31+budget(self.width,b,self.wide) and start<=255*256**31,"layout")
        return nodes

    def project(self,k,v):
        check(0<=k<SLOTS and 0<=v<M,"fields")
        n = PROFILES[k%3][1]
        if self.step:
            granularity = n*self.step
            q = max(1,(v+granularity-1)//granularity)
            return None if q>self.count else q*granularity
        return v if self.wide or v%n==0 and v<n*self.count else None

    def short(self,k,v):
        n = PROFILES[k%3][1]
        if self.step:
            check(self.project(k,v)==v,"canonical bin")
            return v//(self.step*n)-1
        return v//n if v%n==0 and v<n*self.count else None

    def nonshort(self,k,v):
        n = PROFILES[k%3][1]
        return v-min(self.count,(v+n-1)//n)

    def restore(self,k,r):
        n = PROFILES[k%3][1]
        if r>=(n-1)*self.count:
            return r+self.count
        q,tail = divmod(r,n-1)
        return n*q+tail+1

    def blocks(self,m):
        b = self.count
        start = 0
        for j in range(m):
            sizes = [b]*j+[M-b]+[M]*(m-j-1)
            yield j,start,start+prod(sizes),sizes
            start += prod(sizes)

    def prefix(self,entry):
        if not entry:
            return b""
        keys = sorted(entry)
        m = len(keys)
        check(0<m<=8 and 0<=keys[0] and keys[-1]<SLOTS,"slots")
        position = sum(comb(k,j+1) for j,k in enumerate(keys))
        raw = [entry[k] for k in keys]
        check(all(0<=v<M for v in raw),"totals")
        values = [self.short(k,entry[k]) for k in keys]
        if None not in values:
            rank = number(values,[self.count]*m)
            w = self.width
        else:
            check(self.wide,"wide disabled")
            j = values.index(None)
            _,start,_,sizes = list(self.blocks(m))[j]
            rank = start+number(values[:j]+[self.nonshort(keys[j],raw[j])]+raw[j+1:],sizes)
            w = 4
        depth,lo,end,size = self.tree[m,w]
        word = lo+position*size+rank
        check(lo<=word<end,"range")
        return word.to_bytes(depth,"big")

    def restore_entry(self,m,w,rank):
        _,_,_,size = self.tree[m,w]
        pos,r = divmod(rank,size)
        keys = indices(m,pos)
        if w==self.width:
            j = m
            vals = digits(r,[self.count]*m)
        else:
            j,start,_,sizes = next(x for x in self.blocks(m) if x[1]<=r<x[2])
            vals = digits(r-start,sizes)
            vals[j] = self.restore(keys[j],vals[j])
        for i in range(j):
            n = PROFILES[keys[i]%3][1]
            vals[i] = n*(self.step*(vals[i]+1) if self.step else vals[i])
        return dict(zip(keys,vals,strict=True))

    def receive(self,t,read):
        check(t in range(1,145) and t%12,"live boundary")
        x = exact(read,1)[0]
        if x<BASE:
            fresh = True
            def buffered(n):
                nonlocal fresh
                if fresh:
                    check(n==1,"support marker")
                    fresh = False
                    return bytes([x])
                return read(n)
            return {},SUPPORT.receive(t,buffered)[0]
        check(x<255,"terminal reserved")
        consumed = 1
        for (m,w),(depth,lo,end,_) in self.tree.items():
            if depth>consumed:
                width = depth-consumed
                x = (x<<(8*width)) | int.from_bytes(exact(read,width),"big")
                consumed = depth
            if lo<=x<end:
                return self.restore_entry(m,w,x-lo),SUPPORT.receive(t,read)[0]
        raise ValueError("unused code")

    def transmit(self,t,entry):
        mask = 1<<(t%384)
        prefix = self.prefix(entry)
        stream = BytesIO(prefix+SUPPORT.encode(t,mask))
        received,r = self.receive(t,stream.read)
        check((received,r)==(entry,mask) and not stream.read(),"restored")
        check(len(prefix)<=len(entry)*self.debit,"debit")
        return received,len(prefix)


NAMES = ("legacy","escape","short","upper50","upper100")
CODES = dict(escape=Codec(3,3377,True),short=Codec(3,3602),
             upper50=Codec(2,14,step=50),upper100=Codec(2,14,step=100))
