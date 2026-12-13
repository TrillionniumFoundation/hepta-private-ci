"""Train head-specific simplex coefficients from out-of-actor predictions.

Weights combine predictions in a fixed aligned output space. They do not
define a distribution on complete strategies, unlike joint.py.
"""
from masks import restricted
import media as m
from media import np,json,Path,sys
from unittest.mock import patch
from scipy.optimize import minimize
import timing


def fit(e):
    n = len(e)
    gram = e @ e.T / e.shape[1]
    sol = minimize(lambda w:w@gram@w, np.full(n,1./n),jac=lambda w:2*gram@w,
                   constraints=[dict(type="eq",fun=lambda w:w.sum()-1,jac=lambda w:np.ones(n))],
                   bounds=[(0.,1.)]*n,method="SLSQP",options=dict(ftol=1.e-14,maxiter=2000))
    w = np.maximum(sol.x,0)
    w /= w.sum()
    gap = 2*((w@gram@w)-(gram@w).min())
    if gap > 1.e-7 or not np.isfinite(gap):
        raise ArithmeticError(gap)
    return w,float(gap)


def forecast(data):
    parts = []
    names = []
    for event in (False,True):
        for mask in range(1,16):
            with patch.object(m,"encode",restricted(mask)):
                a,x,p,y,s = m.banks(data,event)
            names.append(("E" if event else "P")+str(mask))
            # Keep compact predictions until the individual quadratic solves.
            parts.append([[z.astype(np.float32) for z in row] for row in p])
    # The last call has full visible inputs. timing.design reads only its raw slots.
    fit_ids = np.flatnonzero(a<48)
    def solve(indices):
        pred = [[],[],[]]
        record = []
        for t in range(3):
            for j in range(4):
                bank = np.stack([parts[i][t][j] for i in indices]).astype(float)
                diff = (bank[:,fit_ids]-y[j][fit_ids]).reshape(len(indices),-1)
                w,gap = fit(diff)
                result = np.einsum("i,ijk->jk",w,bank)
                if j:
                    result = np.rint(255*result)/255
                else:
                    result /= result.sum(1,keepdims=True)
                pred[t].append(result)
                record.append(dict(t=t,head=j,gap=gap,event=float(sum(w[i] for i,k in
                        enumerate(indices) if names[k][0]=="E")),
                        weights={names[k]:float(l) for k,l in zip(indices,w,strict=True) if l>1.e-10}))
        values,_,_ = m.costs(pred,y,s)
        decision,_,test,first,second = timing.policies(a,x,pred,values)
        ids = np.split(test,[len(data[2][0])])
        def metrics(q):
            return {k:float(np.log(np.mean([values[r,plan[r]].mean()
                     for i in np.unique(a[q]) for r in [q[a[q]==i]]]))/m.ETA)
                     for k,plan in decision.items()}
        return dict(fixed=[first,second],fits=record,reference=metrics(ids[0]),
                    two_phrases=metrics(ids[1]))
    return dict(plain=solve(range(15)),both=solve(range(30)))


if __name__=="__main__":
    base,extra = map(Path,sys.argv[1:])
    d,_ = m.load_cache(base)
    d2,_ = m.load_cache(base,extra)
    print(json.dumps(forecast(d+[d2[-1]]),allow_nan=False))
