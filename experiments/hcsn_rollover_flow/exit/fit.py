"""Search for a polynomial certificate by cancelling homogeneous drift terms."""
import math,json
import numpy as np
from pathlib import Path

def drift():
    raw=json.loads(Path(__file__).with_name('drift.json').read_text())
    A,B=(np.mean(np.array(raw['series'],float),axis=-1)*1.e-15).T
    return ({**{(i+1,0):a for i,a in enumerate(A)},(0,1):np.sqrt(.03)},
            {**{(i+1,0):b for i,b in enumerate(B)},(0,1):-.03})

from algebra import add,grad,prod,scale,power

def normal(n):
    A,B=drift()
    a,b,c,d=A[1,0],A[0,1],B[1,0],B[0,1]
    r=-(a+d)
    V={(2,0):1.,(1,1):(d-a)/c,(0,2):-b/c}
    beta={}
    def lie(f):
        return add(prod(grad(f,0),A),prod(grad(f,1),B),scale(r,f))
    for m in range(3,n+1):
        keys=[(i,m-i) for i in range(m+1)]
        def block(f):
            return np.array([f.get(k,0.) for k in keys])
        rhs=block(add(scale(-1,lie(V)),*[scale(coeff,power(V,k)) for k,coeff in beta.items()]))
        M=np.stack([block(lie({k:1.})) for k in keys],axis=1)
        if m%2==0:
            M=np.column_stack((M,-block(power(V,m//2))))
            # Keep pure u^m terms at zero.
            bottom=np.zeros(m+2);bottom[m]=1.
            M=np.vstack([M,bottom]);rhs=np.r_[rhs,0.]
        y=np.linalg.solve(M,rhs)
        if m%2==0:beta[m//2]=y[-1]
        V.update({k:val for k,val in zip(keys,y)})
    return V,beta
