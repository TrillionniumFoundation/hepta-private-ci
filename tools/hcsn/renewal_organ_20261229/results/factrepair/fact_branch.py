"""Immutable copy-on-write fact branches and support-aware evidence.
Formula model for Q24 only, without loading a HIA runtime.
"""
from dataclasses import dataclass
from types import MappingProxyType as freeze
from fact_repair import Q,LIMIT,number,check,key,rel,state

@dataclass(frozen=True)
class Cell:
    y:object
    support:frozenset

HOLE=Cell(None,frozenset())

def token(s):
    check(type(s) is str and len(s)>0,'source token')
    return s

def insert(old,y,w):
    y=state(y);w=token(w)
    check(old.y in (None,y),'nonfunctional duplicate')
    return Cell(y,old.support|{w})

@dataclass(frozen=True,eq=False)
class Branch:
    parent:object
    cells:object

    @classmethod
    def seed(cls,rows):
        """Rows (P,x,y,source). Repeated support is idempotent."""
        z={}
        for p,x,y,s in rows:
            k=key((p,x));z[k]=insert(z.get(k,HOLE),y,s)
        return cls(None,freeze(z))

    def cell(self,k):
        k=key(k);cur=self
        while cur is not None:
            if k in cur.cells:return cur.cells[k]
            cur=cur.parent
        return HOLE

    def read(self,p,x):return self.cell((p,x)).y

    def edit(self,events):
        """Ordered transaction: put replaces; add requires equal value; remove
        drops one source; del masks the ancestor; inherit clears this local edit.
        """
        z={}
        for op,p,x,*body in events:
            k=key((p,x));old=z[k] if k in z else self.cell(k)
            if op=='put':z[k]=insert(HOLE,*body)
            elif op=='add':z[k]=insert(old,*body)
            elif op=='remove':
                s,=body;s=token(s)
                check(s in old.support,'missing support')
                remain=old.support-{s}
                z[k]=Cell(old.y,remain) if remain else HOLE
            elif op=='del' and not body:z[k]=HOLE
            elif op=='inherit' and not body:z.pop(k,None)
            else:raise ValueError('invalid event')
        return type(self)(self,freeze(z))

    def delta(self,new):
        """Symmetric ancestry comparison; endpoints may be siblings or ancestors."""
        chain=set();cur=self
        while cur is not None:
            chain.add(cur);cur=cur.parent
        seen=set();cur=new
        while cur is not None and cur not in chain:
            seen.update(cur.cells);cur=cur.parent
        check(cur is not None,'unrelated branches')
        a=self
        while a is not cur:
            seen.update(a.cells);a=a.parent
        meaning={};sources=set();lost=set()
        for k in seen:
            old=self.cell(k);now=new.cell(k)
            if old.y!=now.y:meaning[k]=now.y
            if old!=now:sources.add(k)
            if old.y!=now.y or (old.y is not None and not old.support&now.support):
                lost.add(k)
        return meaning,frozenset(sources),frozenset(lost)

    def page(self,p,b):
        p=rel(p);b=number(b)
        check(0<=10*b<LIMIT,'page range')
        low=[0]*10;high=[0]*10;mask=0
        for i in range(10):
            x=b*10+i
            if x>=LIMIT:break
            y=self.read(p,x)
            if y is not None:
                mask|=1<<i
                high[i],low[i]=divmod(y,Q)
        return mask,tuple(low),tuple(high)

    def formula(self,p,x):
        x=state(x);b,t=divmod(x,10);mask,low,high=self.page(p,b)
        if not (mask>>t&1):return None
        z=[Q if i==t else 0 for i in range(10)]
        def linear(row):
            v=sum(w*h for w,h in zip(row,z))
            check(v%Q==0 and v<1<<48,'linear range')
            return v//Q
        return linear(low)+Q*linear(high)

def classify(index,old,new):
    semantics,sources,lost=old.delta(new)
    return dict(semantic=index.touched(semantics),full_support=index.touched(sources),
                no_old_witness=index.touched(lost))
