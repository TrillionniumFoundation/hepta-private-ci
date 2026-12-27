"""Readout-only obstruction at cheap 627. Rational check independent of NNLS."""
from reduced import (HERE,json,digest,plan,F,BASE,check,tag,serial,np,
                     Counter,CTX)
from task import inputs,BASE_WORDS
from native import RADIUS
from misses import panels
from scipy.optimize import nnls
from scipy.linalg import solve_triangular

ERR=F(1,2**26)


def terms():
    p=panels()['cheap'][627]
    target=plan(p)[0]['reduced']
    assert tag(serial(target))==json.loads((HERE/'misses.json').read_bytes())[
        'results']['cheap']['failed']['627']['goal']
    t=target[0][1]
    states,_,labels=check(p,t)
    rows=[]
    for r in t:
        s=states[r.path]
        assert r.q==labels[r.path] and r.q in (0,1)
        rows.append((2*int(r.q)-1)*inputs(p,s,BASE.predict(p,s)))
    H=np.stack(rows)
    assert np.max(abs(H))<=1 and np.max(abs(BASE_WORDS[3]))+float(RADIUS)<16
    return H


def propose(H):
    gram=H@H.T
    gram[np.diag_indices_from(gram)]+=2**-30
    L=np.linalg.cholesky(gram)
    y=solve_triangular(L,-H@BASE_WORDS[3],lower=True)
    solution,_=nnls(L.T,y)
    return [(i,int(round(v*2**24))) for i,v in enumerate(solution) if round(v*2**24)>0]


def bound(H,weights):
    """For each terminal require signed real logit >= -ERR."""
    assert all(type(v)==int and v>=0 for i,v in weights)
    v=[sum(k*F(H[i,j]) for i,k in weights) for j in range(H.shape[1])]
    deficit=-sum(x*F(y) for x,y in zip(v,BASE_WORDS[3],strict=True))-ERR*sum(k for i,k in weights)
    norm2=sum(x*x for x in v)
    assert deficit>0 and norm2>0
    return deficit**2/norm2


def run():
    H=terms()
    weights=propose(H)
    minimum=bound(H,weights)
    assert minimum>RADIUS**2
    return dict(example='cheap 627',targets=len(H),signed_logit_tolerance=str(ERR),
                minimum_squared=str(minimum),approximate_radius=float(np.sqrt(float(minimum))),
                weights=weights,pins={k:digest(HERE/k) for k in ('budget.py','misses.json')},
                rows=tag(H.tolist()))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
