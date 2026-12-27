from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'e6_multiread'
sys.path.insert(0,str(OLD))
from reduced import (F,np,tag,plan,serial,digest,CTX,BASE,check,json,Counter,
                     worlds,exposures)
from rescue import (features,forward,equations,H,O,trial,solve,panels,
                    joint_read,joint_check,inputs)
from task import present,MODEL
from scipy.optimize import minimize,nnls
from scipy.linalg import solve_triangular

R=.625
LIMIT=2.**-15
M=LIMIT*1.2


def get():
    p=panels()['cheap'][627]
    batch=plan(p)[0]['reduced']
    assert tag(serial(batch))==json.loads((OLD/'misses.json').read_bytes())[
        'results']['cheap']['failed']['627']['goal']
    t=batch[0][1]
    return p,t,features(p,t)


def ids(coords):
    return np.array(list(range(196))+[196+86*i+j for i,j in coords],dtype=int)


def derivative(c,x,ij=None):
    gap,z,h,pre,A=forward(c,x)
    coef=c.competition.copy()
    coef[:,3]*=(1-np.tanh(z[c.index,3]/2)**2)/2
    early=(coef@A[:,:48])*(1-h[c.index,:48]**2)
    W2=(coef[:,:,None]*h[c.index,None,:]).reshape(len(coef),196)
    if ij is None:
        return gap,W2,early
    i,j=ij.T
    W1=early[:,i]*c.features[c.index][:,j]
    return gap,np.column_stack((W2,W1))


def sqp(c,coords,margin=M):
    n=len(coords)
    active=ids(coords)
    q=np.array(coords).reshape(n,2).astype(int)
    def expand(z):
        y=np.zeros(4324)
        y[active]=z
        return y
    opt=minimize(lambda v:(.5*v@v,v),np.zeros(n+196),jac=True,method='SLSQP',
                 constraints=dict(type='ineq',jac=lambda v:derivative(c,expand(v),q)[1],
                         fun=lambda v:forward(c,expand(v))[0]-margin),
                 options=dict(ftol=1.e-11,maxiter=256))
    return expand(opt.x),opt


