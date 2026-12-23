"""Markov-chain approximation with unconstrained interior stop decisions."""
import numpy as np
from scipy.linalg import solve_banded


def solve(source,cost,a,discount,n):
    grid=np.linspace(-1.,1.,n+1)
    h=2./n
    rate=1./h**2
    data=source(grid)
    stop=np.ones(n+1,dtype=bool)
    for i in range(n+4):
        # A v = y + z R(v) after the rows selected to intervene
        # have been replaced by the equation v_i = cost + discount R(v).
        op=np.zeros((3,n+1))
        op[1]=np.where(stop,1.,1.+2.*rate)
        op[0,1:]=np.where(stop[:-1],0.,-rate)
        op[2,:-1]=np.where(stop[1:],0.,-rate)
        if not stop[-1]:op[2,-2]=-2.*rate
        rhs=np.c_[np.where(stop,cost,data),discount*stop]
        y,z=solve_banded((1,1),op,rhs).T
        base=np.interp(a,grid,y)
        carry=np.interp(a,grid,z)
        if not 0.<=carry<1.:raise ValueError('invalid renewal factor')
        value=y+z*(base/(1.-carry))
        immediate=cost+discount*np.interp(a,grid,value)
        adjacent=value[:-2]+value[2:]
        future=np.r_[0.,(data[1:-1]+rate*adjacent)/(1.+2.*rate),
                     (data[-1]+2.*rate*value[-2])/(1.+2.*rate)]
        better=immediate<future
        better[0]=True
        if np.array_equal(better,stop):break
        stop=better
    else:raise RuntimeError('policy iteration did not terminate')
    best=np.minimum(immediate,future)
    best[0]=immediate
    gap=float(abs(value-best).max())
    last=np.where(stop)[0][-1]
    midpoint=grid[last]+h*.5
    contiguous=bool(stop[:last+1].all() and 0<last<n)
    return grid,value,dict(n=n,h=h,iterations=i+1,bellman=gap,midpoint=midpoint,
                           contiguous=contiguous,reset_value=float(np.interp(a,grid,value)))

