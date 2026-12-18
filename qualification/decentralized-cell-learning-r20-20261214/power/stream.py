"""Bounded-score test, exact integrated randomization for small streams and endpoint shadow."""
from optimal import ALPHA,rational,F,boundary,product,poly,reject,envelope,json
from math import comb

class Trial:
    def __init__(self,n,alpha=ALPHA):
        self.n=n
        self.alpha=rational(alpha)
        self.final=None
        self.k,self.q=boundary(n,alpha)
        # Integrate all hidden Bernoulli draws. Keep only counts up to k,
        # since excess mass always contributes one at terminal time.
        self.coef=[F(1)]
        self.count=0
    def add(self,x):
        if type(x) not in (int,F) or not -1<=x<=1 or self.count>=self.n:
            raise ValueError('bounded rational score required within horizon')
        p=(F(x)+1)/2
        if len(self.coef)<=self.k:self.coef.append(F(0))
        for j in range(len(self.coef)-1,0,-1):
            self.coef[j]+=(self.coef[j-1]-self.coef[j])*p
        self.coef[0]*=1-p
        self.count+=1
    def chance(self):
        # Complete the horizon using the null boundary coin at p=1/2.
        r=self.n-self.count
        c=[comb(r,j) for j in range(r+1)]
        upto=[]
        s=0
        for z in c:
            s+=z
            upto.append(s)
        assert s==1<<r
        accept=F(0)
        for j,w in enumerate(self.coef):
            cut=self.k-j
            accept+=w*((upto[cut]-self.q*c[cut]) if cut<=r else s)
        return 1-accept/s
    def wealth(self):
        if self.final is not None:return F(self.final)/self.alpha
        return self.chance()/self.alpha
    def finish(self,draw=None):
        """Use fresh independent uniform randomness once. Draw injection is for exact tests."""
        if self.count!=self.n:raise ValueError('incomplete horizon')
        if self.final is not None:return self.final
        if draw is None:
            from secrets import randbelow
            draw=randbelow
        q=self.chance()
        j=draw(q.denominator)
        if type(j) is not int or not 0<=j<q.denominator:raise ValueError('invalid uniform draw')
        self.final=int(j<q.numerator)
        return self.final

def test():
    from copy import deepcopy
    grid=[F(-1),F(-1,3),F(0),F(1,3),F(1)]
    comparisons=series=0
    n=6
    def walk(prefix,v):
        nonlocal comparisons,series
        t=v.chance()
        assert 0<=t<=1 and t==reject(prefix+[F(0)]*(n-len(prefix)),v.alpha)
        if len(prefix)==n:
            series+=1
            return t
        children=[]
        for x in grid:
            child=deepcopy(v)
            child.add(x)
            children.append(walk(prefix+[x],child))
        assert children[0]<=children[4]
        for x,h in zip(grid,children,strict=True):
            assert h==children[0]*(1-x)/2+children[4]*(1+x)/2
            comparisons+=1
        return t
    assert walk([],Trial(n))==ALPHA
    invalid=0
    a=Trial(2)
    for x in [F(-2),True,0.2,F(3,2)]:
        try:a.add(x)
        except ValueError:invalid+=1
    assert a.count==0
    a.add(0);a.add(1)
    try:a.add(0)
    except ValueError:invalid+=1
    assert invalid==5
    assert boundary(6,F(1,4))
    for n,alpha in [(6,0.25),(True,ALPHA),(0,ALPHA)]:
        try:Trial(n,alpha)
        except (TypeError,ValueError):invalid+=1
    assert invalid==8
    checks=0
    for seq in product((-1,0,1),repeat=3):
        t=Trial(3,F(1,4))
        for x in seq:t.add(x)
        prob=t.chance()
        count=0
        for j in range(prob.denominator):
            z=deepcopy(t)
            outcome=z.finish(lambda cap:j)
            assert z.finish(lambda cap:cap)==outcome and z.wealth()==4*outcome
            checks+=1
            count+=outcome
        assert count==prob.numerator
    assert checks>0
    # V2 still uses its unscaled account updates. Only the information bound
    # changes if the design guarantees a smaller support.
    from optimal import display
    examples={}
    for n in (40,4096):
        for gap in (9,43,92):
            for scale in (F(1),F(1,2)):
                delta=F(gap,1280)/scale
                examples[f'{n}:{gap}:{scale}']=display(envelope(n,delta))
    return dict(terminal_checks=checks,streams=series,affine_checks=comparisons,rejected=invalid,scale=10**8,
                paired_gap_support_sensitivity=examples)
if __name__=='__main__':
    print(json.dumps(test(),sort_keys=True,indent=2))
