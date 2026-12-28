"""Check the exact anchor, the history approximation, and both damped solves."""
from local import (mixer, roll, local_gradient, initial_metric, solve, train, data,
                   initialize, np, B, Path, sys, D)
from bench import MODES, HYPER
from scipy.special import logsumexp
import json


def verify(mode,rows):
    op,tag,reader=mixer(mode)
    p=initialize(rows)
    rng=np.random.default_rng(431)
    out=[]
    batch=rows[:B]
    for size in (0.,.3):
        p["w"][:]=rng.normal(size=(D,D))*(size/np.sqrt(D))
        f=roll(op,tag,p,batch,True)
        m,v=f[-2:]
        error=float(np.abs(v-roll(op,tag,p,batch,False)[-1]).max())
        grads=local_gradient(op,p,f)
        _,_,g=train.loss(op,reader,p,batch,True)
        loc=dict(e=grads[0][:train.V],w=grads[0][train.V:],h=grads[1][:D],b=grads[1][D])
        def score(params):
            x=params["e"][f[0].ravel()]
            y=np.tanh(x+m@params["w"])@params["h"]+params["b"]
            return np.mean(logsumexp(y,axis=1)-y[np.arange(len(y)),f[1]])
        fd={}
        for k,value in p.items():
            d=rng.normal(size=value.shape)
            d/=np.linalg.norm(d)
            eps=2.e-5
            val=lambda step:score({**p,k:value+step*d})
            fd[k]=float(abs((val(eps)-val(-eps))/(2*eps)-np.sum(d*loc[k])))
        gap={k:float(np.linalg.norm(g[k]-loc[k])) for k in g}
        record=dict(feedback_scale=size,reconstruction=error,local_fd=fd,full_difference=gap)
        if error>1e-11 or max(fd.values())>1e-8 or max(gap["h"],gap["b"])>1e-10:
            raise ArithmeticError(record)
        if size==0:
            if max(gap.values())>1e-10:
                raise ArithmeticError("anchor identity")
            _,_,reg,outreg,_=HYPER
            factors=initial_metric(op,p,f,reg,outreg)
            errors=[]
            for (mat,lower),rhs in zip(factors,grads):
                factor=np.tril(mat) if lower else np.triu(mat).T
                direction=solve((mat,lower),rhs)
                residual=factor@(factor.T@direction.ravel()) - rhs.ravel()
                errors.append(float(np.linalg.norm(residual)))
            if max(errors)>1e-9:
                raise ArithmeticError(errors)
            record["solve_residual"]=errors
        elif min(gap["w"],gap["e"])<1.e-7:
            raise ArithmeticError("test should expose omitted history derivative")
        out.append(record)
    return out


if __name__=="__main__":
    x,_,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    print(json.dumps({k:verify(k,rows) for k in MODES},indent=2,allow_nan=False))
