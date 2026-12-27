from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
PREV=ROOT.parent/'e6_exact_min'
sys.path.insert(0,str(PREV))
from source import *
from moving import decode,move,lattice,encode
from proof_read import verify,PARENT,altered
from core import derivative
from scipy.optimize import nnls,linprog,minimize
from scipy.linalg import solve_triangular


def initial(key):
    p,t,c,*_=sample(key)
    ref=json.loads((PREV/'moving.json').read_bytes())['results'][key]
    x=decode(ref['patch']).astype(float)
    ids=np.array(ref['positions'])
    return c,ids,x


def gradient(c,ids,x0=None,margin=3.15e-5):
    k=ids[ids>=196]-196
    ij=np.stack(divmod(k,86),1)
    cols=ids.copy()
    cols[ids>=196]=196+np.arange(len(k))
    def expand(v):
        x=np.zeros(4324)
        x[ids]=v
        return x
    start=np.zeros(len(ids)) if x0 is None else x0[ids]
    res=minimize(lambda v:(.5*v@v,v),start,jac=True,method='SLSQP',
            constraints=dict(type='ineq',fun=lambda v:forward(c,expand(v))[0]-margin,
                 jac=lambda v:derivative(c,expand(v),ij)[1][:,cols]),
                 options=dict(ftol=1.e-11,maxiter=160))
    return expand(res.x),res


