"""Test the minimax visible revision by direct enumeration, including asymmetric clipping."""
from itertools import product
import numpy as np
from interval_box import projection,protect


def test():
    n = 0
    for lo,hi in ((0,3),(-2,1)):
        grid = np.array(list(product(range(lo,hi+1), repeat=2)),np.int64)
        for v in grid:
            for r in range(hi-lo+1):
                feasible = grid[np.max(abs(grid-v),axis=1)<=r]
                error = np.square(grid[:,None]-feasible).sum(-1)
                for z,old in zip(grid,error):
                    y,c,b = projection(z,v,lo,hi,r)
                    worst = np.min(old[None]-error,axis=1)
                    assert c==max(worst) and b==worst[np.all(grid==v,axis=1)][0]
                    assert np.array_equal(grid[worst==c],y[None])
                    n+=int(error.size)
    x = np.array([1,1,-1,0],np.int64)
    mask = np.array([True,False,True,False])
    v = np.array([0,0],np.int64)
    out,c,b,u = protect(x,v,mask,{"a":-x[mask]},-2,1,1)
    assert np.array_equal(out,x[~mask]) and c==0 and b==-1 and not np.any(u["a"][2])
    print(n,"visible alternatives and truths, unique projection, copying counterexample")


if __name__=="__main__":
    test()
