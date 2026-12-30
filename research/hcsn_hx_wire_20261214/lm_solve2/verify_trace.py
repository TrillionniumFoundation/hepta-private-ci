"""Check causal trace response and its contractions, with reset between blocks."""
from trace_fit import Eligibility, direction, initialize, train, data, np, Path, sys, T, V, D, roll, mixer
from bench import MODES
import json


def verify(mode,rows):
    op,sender,_=mixer(mode)
    eligibility=Eligibility(mode)
    lag,eta,drive,part=eligibility.args
    p=initialize(rows)
    rng=np.random.default_rng(71)
    p["w"][:]=rng.normal(size=(D,D))*(.3/np.sqrt(D))
    f=roll(op,sender,p,rows[:2],True)
    ids,targets,m,v=f
    k=np.column_stack((np.eye(V)[ids.ravel()],m)).reshape(2,T,-1)
    # Construct the scalar impulse directly by perturbing the nonlinear network.
    x=np.zeros((2,T,D))
    eps=1.e-5
    x[0,0]=np.arctanh(eps)
    x[1,0]=-x[0,0]
    wire=train.Kernel.move(op,sender,x,np.zeros((D,D)))[0][:,:,0]
    taps=(wire[0]-wire[1])/(2*eps)
    delay=np.arange(T)[:,None]-np.arange(T)[None,:]
    H=np.where(delay>0,taps[delay-1],0.)
    by_matrix=(H@k).reshape(-1,V+D)
    first=eligibility.response(ids,m)
    by_cpp=eligibility.response(ids,m,first)
    second=(H@by_matrix.reshape(2,T,-1)).reshape(-1,V+D)
    # The following dense expression is a check only. Training never forms H.
    z=v@p["h"]+p["b"]
    z-=z.max(1,keepdims=True)
    prob=np.exp(z)
    prob/=prob.sum(1,keepdims=True)
    prob[np.arange(len(z)),targets]-=1
    u=(prob@p["h"].T)*(1-v*v)/len(z)
    rhs=k.reshape(-1,V+D).T@u
    lhs=direction(op,p,f,eligibility,.65,2)
    for a in (by_matrix,second):
        u=.65*u@p["w"].T
        rhs+=a.T@u
    error=dict(impulse=float(np.max(np.abs(first-by_matrix))),
               second=float(np.max(np.abs(by_cpp-second))),
               combined=float(np.max(np.abs(np.vstack((lhs["e"],lhs["w"]))-rhs))),
               reset=float(np.max(np.abs(first[::T]))))
    if max(error.values())>1e-7 or error["reset"]!=0:
        raise ValueError(error)
    return error


if __name__=="__main__":
    x,_,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    print(json.dumps({mode:verify(mode,rows) for mode in MODES},indent=2,allow_nan=False))
