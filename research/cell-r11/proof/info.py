"""Lower bound on path information needed to beat a fixed margin in all six cells."""
from assess import *

BITS_GRID = 10**6
EXP_GRID = 10**12
DELTA = SCALE//1000


def project(dual, workers, table, kind="both"):
    """Each row is a prior path, each column a schedule. Values are rounded UP."""
    assert len(dual) in (6,18) and sum(dual)==Q and min(dual)>=0
    result = []
    for p in workers:
        x = values(table,p)
        v = x-x[0]
        if kind=="paired_controls":
            v = np.column_stack([v, x-x[INDEX & ONLY_TOP],x-x[INDEX & ONLY_JUDGE]])
        if kind=="all_controls":
            v = np.column_stack([v, x-x[ONLY_TOP],x-x[ONLY_JUDGE]])
        assert int(np.abs(v).max()+DELTA+1)*Q<2**63
        result.append((v+1-DELTA)@dual)
    return np.stack(result)


def optimize(A):
    """Choose the exponent test direction on a small evolving subset, then check all columns."""
    from scipy.optimize import minimize
    from scipy.special import logsumexp, softmax
    n = len(A)
    V = A/(Q*DELTA)
    active = [0, int(V.mean(axis=0).argmax()), 65535]
    y = np.zeros(n+2)
    for iteration in range(150):
        sub = V[:,active].T
        def lim(z):
            return z[-1] - logsumexp(z[:-2]+z[-2]*sub,axis=1)+np.log(n)
        def jac(z):
            p = softmax(z[:-2]+z[-2]*sub,axis=1)
            return np.column_stack([-p,-(p*sub).sum(axis=1),np.ones(len(sub))])
        v = np.r_[np.full(n,-1/n),0.,1.]
        fit = minimize(lambda z: z@v, y, jac=lambda z: v, method="SLSQP",
                       bounds=[(-200.,200.)]*n+[(0.,200.),(-200.,200.)],
                       constraints=[dict(type="ineq",fun=lim,jac=jac)],
                       options=dict(maxiter=500, ftol=1e-10))
        y = fit.x
        a = y[:-2,None]+y[-2]*V
        vals = logsumexp(a,axis=0)-np.log(n)
        idx = int(vals.argmax())
        if iteration%5==0:
            print(iteration,fit.message,y[-2],-fit.fun/np.log(2),(y[:-2].mean()-vals[idx])/np.log(2),flush=True)
        if vals[idx] <= y[-1]+1.e-7 or idx in active:
            break
        active.append(idx)
    h = np.rint((y[:-2]-y[:-2].mean())*BITS_GRID).astype(int)
    h[-1] -= h.sum()
    return h.tolist(),int(round(y[-2]*BITS_GRID))


def ceildiv(a,b):
    return -((-a)//b)


def exp_upper(numer, denom):
    """Integer upper bound for exp(numer/denom), in units of 1/EXP_GRID."""
    assert denom>0
    scale = 10**40
    size = 2**30
    base = size*denom
    assert base>numer
    value = ceildiv(scale*base,base-numer)
    for _ in range(30):
        value = ceildiv(value*value,scale)
    return ceildiv(value*EXP_GRID,scale)


def verify(A, h, t):
    assert len(h)==len(A) and sum(h)==0 and t>=0
    assert type(t)==int and all(type(a)==int for a in h)
    total = np.zeros(A.shape[1],np.int64)
    for i,row in enumerate(A):
        values, ix = np.unique(row,return_inverse=True)
        upper = [exp_upper(int(v)*t+h[i]*Q*DELTA,BITS_GRID*Q*DELTA) for v in values]
        assert min(upper)>0 and max(upper)*len(A) < 2**63
        total += np.array(upper,dtype=np.int64)[ix]
    # If max < n * EXP_GRID / K, then I(path; schedule) > log(K), requiring K+1 symbols.
    maximum = int(total.max())
    return dict(maximum=maximum, path_count=len(A), grid=EXP_GRID,
                min_symbols=ceildiv(len(A)*EXP_GRID,maximum),
                bits_approx=float(np.log2(len(A)*EXP_GRID/maximum)))


def main():
    data = np.load("v10_inputs.npz")
    table = payoffs(data)
    workers = np.load("workers.npz")["workers"]
    results = []
    for line in json.loads(Path("bounds.json").read_text()):
        if line["scope"] != "per_path" or line["active"] not in ("both","all_controls","paired_controls"):
            continue
        dual = line["weights"]
        kind = line["active"]
        A = project(dual,workers,table,kind)
        h,t = optimize(A)
        value = verify(A,h,t)
        print(kind,value,flush=True)
        results.append(dict(kind=kind,dual=dual,h=h,t=t,**value))
        Path("information.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__=="__main__":
    main()
