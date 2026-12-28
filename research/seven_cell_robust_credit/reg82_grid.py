"""Brute-force attainable selectors and independent integer minimization."""
from fractions import Fraction as F
from itertools import product
from lineage_source import check,wire
import sys


def fit(q,alpha,beta):
    # Use the original weights rather than the cancelled HIA expression.
    p=3*q//4
    d=alpha+beta+2
    bottom,mid,high=[F(q*(alpha+i),d) for i in range(3)]
    hf=max(p,round(high))
    if bottom<q//2:
        return round(bottom),max(q//4+1,round(mid)),hf
    x,y=beta*(beta+1),2*alpha*beta
    pool=min(p,round((x*bottom+y*mid)/(x+y)))
    return pool,pool,hf


def attainable(q):
    p=3*q//4
    def pick(items):
        bank=(p,)+items
        return min(bank),min(bank,key=lambda x:abs(2*x-q)),max(bank)
    exact={pick(items) for items in product(range(q+1),repeat=3)}
    expected={(l,m,h) for l,m,h in product(range(q+1),repeat=3)
              if l<=m<=p<=h and q//4<m and abs(2*m-q)<=abs(2*l-q)}
    check(exact==expected)
    check(all(pick((m,l,h))==(l,m,h) for l,m,h in exact))
    return exact


def verify(q):
    import numpy as np
    exact=attainable(q)
    # Minimize over all actual pairs and all actual upper choices separately.
    pairs=sorted({(l,m) for l,m,h in exact})
    highs=sorted({h for _,_,h in exact})
    check(len(pairs)*len(highs)==len(exact))
    x,y=np.array(pairs,dtype=np.int64).T
    z=np.array(highs,dtype=np.int64)
    states=0
    for d in range(5,126):
        a=np.arange(1,d-2,dtype=np.int64)[:,None]
        b=d-2-a
        left=b*(b+1)*(x*d-a*q)**2+2*a*b*(y*d-(a+1)*q)**2
        right=a*(a+1)*(z*d-(a+2)*q)**2
        target=left.min(axis=1)+right.min(axis=1)
        for i,alpha in enumerate(range(1,d-2)):
            beta=d-2-alpha
            l,m,h=fit(q,alpha,beta)
            check((l,m,h) in exact)
            value=(beta*(beta+1)*(d*l-alpha*q)**2
                   +2*alpha*beta*(d*m-(alpha+1)*q)**2
                   +alpha*(alpha+1)*(d*h-(alpha+2)*q)**2)
            check(value==int(target[i]))
            states+=1
    return dict(states=states,menus=(q+1)**3,winners=len(exact),
                pairs=len(pairs),highs=len(highs),scores=states*(len(pairs)+len(highs)))


if __name__=="__main__":
    sys.stdout.buffer.write(wire({q:verify(q) for q in (4,8,16,32,64)}))
