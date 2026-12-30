"""Ten-slot rent-or-buy adapter. Logical reads are counted separately from payment."""
from fractions import Fraction as F
from math import lcm
from random import Random
from fact_repair import check,number,key,result,decode_page,LIMIT

def profile(width,price):
    """Exact minimax factors for a fixed stream, not a timing result.
    Threshold k buys the page before paying for the kth distinct unknown slot.
    Threshold width+1 means never buy.
    """
    w,h=number(width),number(price)
    check(1<=w<=10 and h>=1,'width or price')
    if h==1:
        return 1,F(1),{1:F(1)},F(1)
    if h>=w:
        return w+1,F(1),{w+1:F(1)},F(1)
    k=h if 2*h-1<=w else w+1
    ratio=F(min(2*h-1,w),h)
    t=F(h,h-1)
    j=min(h,w-h)
    excess=F(j)/(h+sum(t**i-1 for i in range(1,j+1)))
    p={i:excess*t**(i-1)/(h-1) for i in range(1,j+1)}
    rest=1-sum(p.values())
    check(rest>=0,'invalid mass')
    if rest:p[w+1]=rest
    return k,ratio,p,1+excess

def draw(probs,rng):
    den=lcm(*(p.denominator for p in probs.values()))
    u=rng.randrange(den)
    for k,p in probs.items():
        u-=int(p*den)
        if u<0:return k
    raise ArithmeticError('mass')

def paid(n,threshold,price):
    return n if n<threshold else threshold-1+price

class Mixed:
    """Pass this object as the key reader to Paths.capture or Paths.repair.
    `known` maps every already-certified slot to its value (including None).
    Use it to exploit narrower widths. A new snapshot requires a new adapter.
    """
    def __init__(self,read,read_page,price,known=None,*,randomized=False,seed=None):
        self.read=read;self.page=read_page;self.h=number(price)
        check(self.h>=1,'price')
        self.known={} if known is None else known
        self.randomized=randomized
        self.rng=Random(seed) if randomized else None
        self.memo={};self.ids={};self.limits={}
        self.rows=0;self.pages=0

    def __call__(self,p,x):
        p,x=key((p,x));k=(p,x);b=x//10;block=(p,b)
        if k in self.known:return self.known[k]
        if block not in self.ids:
            width=sum((p,t) not in self.known for t in range(10*b,min(LIMIT,10*b+10)))
            d,_,probs,_=profile(width,self.h)
            self.limits[block]=draw(probs,self.rng) if self.randomized else d
            self.ids[block]=set()
        used=self.ids[block]
        used.add(x)
        if k not in self.memo:
            if len(used)<self.limits[block]:
                self.memo[k]=result(self.read(p,x));self.rows+=1
            else:
                values=decode_page(p,b,self.page(p,b));self.pages+=1
                for u,v in values.items():
                    if u in self.known:check(self.known[u]==v,'certified mismatch')
                    if u in self.memo:check(self.memo[u]==v,'rental mismatch')
                self.memo.update(values)
        return self.memo[k]

    def invoice(self):
        opt=sum(min(self.h,len(s)) for s in self.ids.values())
        paid_now=self.rows+self.pages*self.h
        check(paid_now>=opt,'underpayment')
        return dict(distinct=sum(map(len,self.ids.values())),rows=self.rows,pages=self.pages,
                    paid=paid_now,offline_optimum=opt)
