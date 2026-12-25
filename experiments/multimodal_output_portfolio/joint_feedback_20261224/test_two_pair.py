"""Small causal pairs. Include unequal displacements, negative payments and forced corrections."""
from itertools import product
from types import SimpleNamespace
from two_pair import np,Pairs,DEN,require
from word_bound import Separate
from test_fluid import miniature
from fluid import utility,BASE


def case(seed):
    src=miniature(seed)
    b=src.book
    b.net=SimpleNamespace(permute=[(0,1,2,3),(0,2,1,3),(0,3,1,2)])
    d=np.tile(np.array([[-6,6,-3,3],[-10,-1,10,1],[-2,-1,1,2],[0]*4]),(4,1,1))
    b.on=b.off+d
    b.on[:,:,1:]-=d[:,:-1]
    return Pairs(b,0)


def value(p,amount):
    z=p.state(amount)
    e=z**2
    e[:,:,0]=-np.log(z[:,:,0])
    e/=p.book.scale
    y=1.-p.fee-e.sum(-1)/8.-e.max(-1)/2.
    return sum(utility(p.l.price(y,m),BASE) for m in (True,False))/2.


def main():
    rng=np.random.default_rng(408)
    p=case(5)
    count=bad=repair=0
    for split in (False,True):
        obj=Separate(p,split)
        op=p if split else p.diagonal
        pivot=np.full(op.n,.55)
        bound=obj.support(pivot,(.5,.5),1.e-5)
        best=-np.inf
        # All one-word quarter schedules or both-pair endpoint schedules.
        for r in product(range(2 if split else 5),repeat=op.n):
            q=np.array(r,float)/(1. if split else 4.)
            z,c=op.settle(q)
            count+=1
            repair+=int(not np.array_equal(z,q*DEN))
            bad+=int((op.real(q)<0.).any())
            v=value(p,c)
            best=max(best,v)
            require(v<bound["upper"]+1.e-12,"integer support")
        print("upper",split,best,bound["upper"])
        for _ in range(300):
            q=rng.uniform(size=op.n)
            z,c=op.settle(q)
            pair=z if split else np.tile(z,2)
            m=pair*p.amount//DEN
            x=m/np.maximum(1,p.amount)
            require(np.max(abs(p.real(x)-c))<1.e-12 and p.real(x).min()>=-1.e-12,"real relaxation")
            require(value(p,c)<=bound["upper"]+1.e-12,"Q24")
    require(count==5**5+2**10 and min(bad,repair)>0,"test coverage")
    print("cases, infeasible inputs, rounded interventions",count,bad,repair)


if __name__=="__main__":
    main()
