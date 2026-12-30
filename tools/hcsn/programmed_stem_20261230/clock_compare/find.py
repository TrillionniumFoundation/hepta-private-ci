"""Optional discovery only. Proof verification needs no optimizer or SciPy."""
from proofs import load,np

def program():
    from scipy.optimize import linprog
    k=10
    y=load().levels()[k]
    use=np.flatnonzero((y>0)&(y<65536))
    digits=np.stack([use//3**(k-1-j)%3 for j in range(k)]).T
    W=np.column_stack((np.ones(len(use)),digits==1,digits==2))
    gold=y[use].astype(float)
    cols=W.shape[1]
    z=np.zeros(cols+1)
    z[-1]=1
    problem=np.column_stack((np.vstack((W,-W)),-np.ones(2*len(use))))
    fit=linprog(z,problem,np.r_[gold,-gold],bounds=(None,None),method='highs-ds')
    assert fit.success
    ix=np.flatnonzero(fit.ineqlin.marginals)
    print('discovery error',fit.fun)
    print('witness addresses',use[ix%len(use)].tolist())
if __name__=='__main__':program()
