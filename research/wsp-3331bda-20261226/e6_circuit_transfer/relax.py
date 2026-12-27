"""Search a finite linear lower bound. No retraining or new probe values."""
from signatures import *
from scipy.optimize import linprog


def inspect(X):
    x=code(X,24)
    i,j=np.triu_indices(x.shape[1],1)
    collisions=(abs(x[:,i]-x[:,j])>4).astype(float)
    r=linprog(-4*np.ones(len(i)),collisions,np.ones(len(X)),method='highs')
    assert r.success
    print('dual',-r.fun,[(int(i[k]),int(j[k]),round(float(r.x[k]),4))
           for k in np.flatnonzero(r.x>1.e-9)])
    t=code(X[:,[4,5,6,7,8]],24)
    print('column support pattern',Counter(tuple(map(int,row))for row in t!=0))
    for b in (12,16,20,24):
        diff=abs(code(X,b)[:,i]-code(X,b)[:,j])
        q=np.sum(diff>4,axis=0)
        print('perbit',b,int(q.min()),int(sum(q<4)),[(int(i[a]),int(j[a])) for a in np.flatnonzero(q<4)[:10]])


if __name__=='__main__':
    f,w=open_train()
    inspect(matrix(f,w)[names(f)<64])
