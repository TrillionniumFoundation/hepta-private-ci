"""Outward, integer-only uncertainty test on a bounded illustrative device class.

The polynomial hypothesis and measurement budget MUST be supplied by the host.
No inference of those assumptions from a few matching measurements is valid.
"""
from itertools import product
import json
import math

import numpy as np

from motor import GRID
from repair import emulator, DOMAINS

# Tensor Lagrange on four equispaced nodes per axis. All coordinates integral.
X = np.array([-4,52,108,164],dtype=np.int64)
Y = X+50
PANEL = np.array(list(product(X,Y)))
DEN = (6*56**3)**2
# Total error in half-pixels for each emulator, including final output quantization.
HALF = {name:(5 if name=='quantized' else 2 if name=='cubic' else 1) for name in DOMAINS}


def cardinal(z,grid):
    t = z[:,None]-grid[None,:]
    return np.stack([v*np.prod(np.delete(t,j,axis=1),axis=1)
                     for j,v in enumerate((-1,3,-3,1))],axis=1)


def coefficients(cmd):
    if cmd.dtype!=np.int64 or cmd.ndim!=2 or cmd.shape[1]!=2:
        raise ValueError('integer command pairs required')
    if np.any(cmd<[X[0],Y[0]]) or np.any(cmd>[X[-1],Y[-1]]):
        raise ValueError('outside interpolation rectangle')
    a=cardinal(cmd[:,0],X)
    b=cardinal(cmd[:,1],Y)
    return (a[:,:,None]*b[:,None,:]).reshape(-1,16)


def bounds(samples,cmd,half):
    if type(half) is not int or not 0<=half<=5:
        raise ValueError('uncertainty budget')
    if (samples.dtype!=np.int64 or samples.shape!=PANEL.shape or
            np.any(samples < -256) or np.any(samples>512)):
        raise ValueError('panel')
    v=coefficients(cmd)
    # The absolute basis sum on this domain is checked over every integer point.
    if np.any(np.abs(v).sum(1)>3*DEN):
        raise ArithmeticError('outside integer bound')
    mid=2*(v@samples)
    radius=(half*(DEN+np.abs(v).sum(1)))[:,None]
    return -((radius-mid)//(2*DEN)), (mid+radius)//(2*DEN)


def act(goal,samples):
    cmd = goal.copy()
    for i in range(12):
        estimate=coefficients(cmd)@samples/DEN
        cmd=np.clip(cmd+np.rint(goal-estimate).astype(int),PANEL[0],PANEL[-1])
    return cmd


def grid_checks():
    ax=np.arange(X[0],X[-1]+1)
    n=np.abs(cardinal(ax,X)).sum(1).max()
    assert int(n)**2 < 3*DEN
    coeff=coefficients(PANEL)
    assert np.array_equal(coeff,np.eye(16,dtype=np.int64)*DEN)
    assert 2*3*DEN*512+5*4*DEN < 2**63
    return {'max_abs_sum_numerator':int(n)**2, 'denominator':DEN}


def study(seed0):
    results={}
    for j,name in enumerate(DOMAINS):
        sums=np.zeros((3,3),int)
        error=0
        for i in range(64):
            env=emulator(name,seed0+1000*j+i)
            measured=env(PANEL)
            command=act(GRID,measured)
            lo,hi=bounds(measured,command,HALF[name])
            actual=env(command)
            if np.any(actual<lo) or np.any(actual>hi):
                raise ArithmeticError('uncovered landing')
            error+=int(np.sum((actual-GRID)**2))
            for k,rad in enumerate((1,3,6)):
                allow=((lo>=GRID-rad)&(hi<=GRID+rad)).all(1)
                hit=(abs(actual-GRID)<=rad).all(1)
                sums[k]+=[int(allow.sum()),int((allow & ~hit).sum()),int(hit.sum())]
        results[name]=dict(n=64*len(GRID),mse=error/(64*len(GRID)),counts=sums.tolist())
    return results


def collision():
    # An x-dependent bump invisible to the entire panel, outside the assumed class.
    c=np.array([[80,130]])
    lo,hi=bounds(PANEL,c,1)
    def bump(x):
        return x + np.c_[10*(x[:,0]==80),np.zeros(len(x),int)]
    assert np.array_equal(bump(PANEL),PANEL)
    assert (hi<c+4).all() and (lo>c-4).all() and np.any(bump(c)>hi)
    return dict(lo=lo.tolist(),hi=hi.tolist(),outside_class=bump(c).tolist())


if __name__=='__main__':
    print(json.dumps(dict(check=grid_checks(),outside=collision(),results=study(21000)),indent=2))
