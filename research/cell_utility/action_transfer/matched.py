"""Same chronological cross-fit matrix for ridge and the two original BP designs."""
from functools import partial
import numpy as np
from .archive import need
from .events import identity
from .model import adam,SEEDS,readout,WIDTH
from .stack import basis
from .nested import source,roll
from .previous import add_context,extended
from .frontier import propagate
from .nested import compare
from .pair import groups

ARMS = {"ridge":None}
for seed in SEEDS:
    for skip in (False,True):
        ARMS[("skip" if skip else "plain")+str(seed)] = (seed,skip)


def project(d):
    return add_context(d,"previous")


def representation(z,h,a,k,msg):
    total = sum(msg.values())
    ids = np.flatnonzero(np.isin(z[-1],list(msg)))
    x = np.empty((len(ids),769))
    counts = np.zeros(len(ids),np.int8)
    for g in groups(msg):
        w = basis(total-msg[2*g]-msg[2*g+1],z[1],k)
        for p in (2*g,2*g+1):
            d = project(source(z,h,a,p,w))
            pos = np.flatnonzero(z[-1][ids]==p)
            need(np.array_equal(d["y"],z[2][ids[pos]]),"original labels")
            x[pos] = d["transform"](w,d["signal"],d["pos"],d["prev"],*d["hist"].T,"main")
            counts[pos] += 1
    need(np.all(counts==1) and np.all(x[:,-1]==1.) and np.isfinite(x).all(),"design")
    return x,z[2][ids],basis(total,z[1],k)


def train(x,y,name):
    if name=="ridge":
        return (readout(x.T@x,x.T@np.eye(int(y.max())+1)[y]),),0
    seed,skip = ARMS[name]
    model,_,t = adam(x.astype(np.float32),y,seed,skip)[8]
    return model,t


def hidden(w,s,t,prev,last,gap,mode,b,skip):
    x = extended(w,s,t,prev,last,gap,mode,"previous").astype(np.float32)
    # Keep evaluation order independent of the number of surviving histories.
    u = np.tanh(np.einsum("ij,jk->ik",x,b,optimize=False))
    return np.column_stack((u,x if skip else x[:,-1:]))


def adapted(d,model):
    if len(model)==1:
        return d,model[0]
    b,r = model
    return dict(d,transform=partial(hidden,b=b,skip=len(r)>WIDTH+1)),r


def trajectory(d,w,model):
    data,r = adapted(d,model)
    def predict(ix,p,l,g):
        s = tuple(a[ix] for a in data["signal"])
        block = data["transform"](w,s,data["pos"][ix],p,l,g,"main")
        c,v = compare(block,r)
        return c,v.astype(np.float64)
    return propagate(data["sizes"],data["y"],r.shape[1],predict)


def rollout(d,w,model,price):
    data,r = adapted(d,model)
    return roll(data,w,r,np.float64(price))


def record(model,t):
    need(all(np.isfinite(m).all() for m in model),"weights")
    return dict(weights=identity(*model),steps=t,parameters=sum(m.size for m in model),
                bytes=sum(m.nbytes for m in model))
