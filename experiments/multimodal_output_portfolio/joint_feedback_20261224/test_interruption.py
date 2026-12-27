"""Independent enumeration of hidden state, interruption and delivery events."""
import math
import numpy as np
from interruption import design, table, moments, decide, assess
from switch import policy


def brute(q,p,hazard,plan,neutral=False):
    i,j,k=plan
    def payoff(cost, *actions):
        x=list(q)
        for a in actions:
            if a:
                x[a-1]=1.
        y=sum(x)/8+min(x)*.5-cost/256
        return -y if neutral else math.exp(-y)
    if not i:
        return payoff(33)
    fees=[0,4,8,8,16]
    f=40+fees[i]
    a=math.exp(-hazard*(f-32)/40)
    out=[(1.-a)*payoff(f)]
    for m in range(2):
        for s,z in enumerate((j,k)):
            w=a*.5*(p[m,i-1] if s else 1.-p[m,i-1])
            if not z:
                out.append(w*payoff(f+1,s*i))
            else:
                b=math.exp(-hazard*fees[z]/40)
                c=f+fees[z]
                out.append(w*(1.-b)*payoff(c,s*i))
                out.append(w*b*(1.-p[m,z-1])*payoff(c,s*i))
                out.append(w*b*p[m,z-1]*payoff(c,s*i,z))
    return math.fsum(out)


def test():
    _,q,p,_=design(9,32,False)
    p[:3]=np.array([np.zeros((2,4)),np.ones((2,4)),np.arange(2.)[:,None]*np.ones((2,4))])
    q[:2]=np.array([[0.]*4,[1.]*4])
    tree=table(q)
    joint=moments(p)
    errors=[]
    for h in (0.,.4,1.,8.):
        for pre in (False,True):
            routes=[(0,0,0)]+[(i,j,k) for i in range(1,5) for j in range(5)
                    for k in range(5) if not pre or j==k]
            for neutral in (False,True):
                chosen=decide(tree,joint,h,pre,neutral)
                actual,_=assess(tree,joint,h,chosen)
                for idx,(row,prob) in enumerate(zip(q,p)):
                    first=chosen[0][idx]
                    plan=(first,*chosen[1][idx,first-1]) if first else (0,0,0)
                    assert plan in routes
                    best=min(brute(row,prob,h,r,neutral) for r in routes)
                    errors.extend([abs(best-brute(row,prob,h,plan,neutral)),
                                   abs(actual[idx]-brute(row,prob,h,plan))])
    for pre in (False,True):
        indep=moments(p,True)
        picked=decide(tree,indep,0.,pre)
        values,_=assess(tree,indep,0.,picked)
        ref=policy(tree,p.mean(1),eta=1.,preset=pre)[1]
        errors.extend(abs(values-np.exp(-ref)))
    assert max(errors)<5e-15
    print(dict(queries=len(errors),max_error=float(max(errors))))


if __name__=='__main__':
    test()
