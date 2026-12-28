"""Exact full-grid costs. Products fit signed 64-bit data on these four clocks."""
import numpy as np

from lineage_rule import BASE,GRID,PAIRS,PARENT,S,loss


def batch():
    w=np.array(GRID,dtype=np.int64)
    pairs=np.column_stack([w[:,i]*w[:,j] for i,j in PAIRS])
    coefficients=np.column_stack((6*w,-pairs))
    def scores(t,v):
        return coefficients@np.asarray(t,dtype=np.int64)+S*S*((w-v)**2).sum(1)
    def run(train,valid,total,center):
        values=scores(train,center)
        allowed=np.array([x is not None for x in valid[:6]])
        values[(w[:,~allowed]>0).any(axis=1)]=1<<60
        proposal=GRID[int(values.argmin())]
        passed=loss(valid,proposal)<loss(valid,PARENT)
        future=GRID[int(scores(total,BASE).argmin())]
        return proposal if passed else PARENT,future,total
    return run
