"""A fixed-horizon exact randomized test with a single-use terminal decision."""
from verify import F,binomial,cutoff,A,SCALE,outward,json
from secrets import randbelow

def coin(x):
    if not 0<=x<=1 or type(x) is not F:raise ValueError('probability')
    if x==0 or x==1:return int(x)
    return int(randbelow(x.denominator)<x.numerator)

class Trial:
    """Only report determined outcomes or a single randomized terminal outcome."""
    def __init__(self,n,l=F(1),u=F(1)):
        if type(n) is not int or n<1:raise ValueError('horizon')
        if any(type(x) not in (int,F) or x<=0 for x in (l,u)):raise ValueError('support')
        self.n,self.l,self.u=n,F(l),F(u)
        self.k,self.q=cutoff(n,self.l,self.u)
        self._t=0
        self._s=0
        self.result=None
    def add(self,x):
        if self.result is not None:raise ValueError('closed')
        if type(x) not in (int,F) or not -self.l<=x<=self.u:raise ValueError('score')
        self._t+=1
        self._s+=coin((x+self.l)/(self.l+self.u))
        if self._s>self.k or (self._s==self.k and self.q==1):self.result=1
        elif self._s+self.n-self._t<self.k:self.result=0
        elif self._t==self.n:self.result=coin(self.q)
        return self.result

def early(n,l,u,d,t):
    k,q=cutoff(n,l,u)
    p=(l+d)/(l+u)
    assert 0<t<=n
    a=binomial(t,p)
    tail=sum(a[k+1:])
    if t>=k and (t==n or q==1):tail+=q*a[k]
    return F(tail,sum(a))

def check():
    # Verify the mixture recursion on all prefix counts, including certainty and tie.
    checked=0
    for l,u in [(F(1),F(1)),(F(1,2),F(1,2)),(F(1),F(1,2))]:
        for n in range(1,24):
            k,q=cutoff(n,l,u)
            for d in [F(0),u/3,u]:
                p=(l+d)/(l+u)
                row=[F(s>k)+q*int(s==k) for s in range(n+1)]
                for t in range(n-1,-1,-1):
                    row=[(1-p)*x+p*y for x,y in zip(row,row[1:])]
                    for s,x in enumerate(row):
                        assert 0<=x<=1
                        if s>k or (s==k and q==1):assert x==1
                        if s+n-t<k:assert x==0
                        checked+=1
                assert row==[early(n,l,u,d,n)]
                if d==0:assert row==[A]
    return checked

def run():
    n=4096
    z={}
    for l,u in [(F(1),F(1)),(F(1,2),F(1,2)),(F(1),F(1,2))]:
        for gap in [9,43,92]:
            d=F(gap,1280)
            z[f'{l}:{u}:{gap}']=[outward(early(n,l,u,d,t)) for t in [3968,4032,4096]]
    return dict(scale=SCALE,checks=check(),positive_by=z,deadlines=[3968,4032,4096])
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
