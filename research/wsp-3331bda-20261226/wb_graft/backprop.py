"""External supervised comparison. Same two query targets and an FP32 sparse delta."""
import numpy as np
from surgery import make_delta

STEPS = 2048
BATCH = 512
RATE = .025
INIT = 80627


def objective(x,off,hbase,y,theta,v):
    hidden = np.maximum(x@theta+off,0)
    logits = hbase+hidden@v
    logits -= logits.max(1)[:,None]
    diff = np.exp(logits)
    denom = diff.sum(1)
    loss = (np.log(denom)-logits[np.arange(len(y)),y]).mean()
    diff /= denom[:,None]
    diff[np.arange(len(y)),y] -= 1
    diff /= len(y)
    return loss,(x.T@((diff@v.T)*(hidden>0)),hidden.T@diff)


def train(host,residual,base,target,embed_delta=None,interface=None):
    """Adam in coordinates reparameterizing allowed sparse writes.

    Without interface: whiten the original frozen activations. With interface:
    use the same static query embedding and sparse coordinate systems as the graft.
    """
    same = interface is not None
    n = len(residual)
    rng = np.random.default_rng(INIT)
    if same:
        inv,read = interface
        # Fixed common bias makes the ReLU gate inactive on QA.
        # The 19th input is the QB intercept, so QB offsets can still be trained.
        units = 33
        scale = 1.
        x = residual@inv.T
        guard = 1000.
        off = guard*(x[:,18:]-1.)
        out = np.column_stack((read,np.zeros(64)))
    else:
        units = 48
        mean = residual.mean(0)
        cov = np.cov(residual.T,bias=True)
        s,u = np.linalg.eigh(cov)
        white = (u/np.sqrt(np.maximum(s,s.max()*1e-8)))@u.T
        x = np.column_stack(((residual-mean)@white,np.ones(n)))
        off = np.zeros((n,1))
        out = np.linalg.pinv(host['unembed'].astype(float))
    scale = max(1.,float((base-base.mean(axis=1,keepdims=True)).std()))
    hbase = base/scale
    theta = rng.standard_normal((x.shape[1],units))/np.sqrt(x.shape[1])
    v = rng.standard_normal((units,10))/np.sqrt(units)
    m = [np.zeros_like(a) for a in (theta,v)]
    r = [np.zeros_like(a) for a in (theta,v)]
    for step in range(1,STEPS+1):
        ix = rng.integers(n,size=BATCH)
        _,grads = objective(x[ix],off[ix],hbase[ix],target[ix],theta,v)
        for j,(a,g) in enumerate(zip((theta,v),grads)):
            m[j] = .9*m[j]+.1*g
            r[j] = .999*r[j]+.001*(g*g)
            a -= RATE/(1-.9**step)*m[j]/(np.sqrt(r[j]/(1-.999**step))+1e-8)
    if same:
        # Logit 9 is a free common offset. Eliminate it to retain nine output columns.
        wi = theta.T@inv+guard*inv[18]
        bi = np.full(units,-guard)
        wo = scale*read@(v[:,:9]-v[:,9:]).T
    else:
        wi = (white@theta[:-1]).T
        bi = theta[-1]-wi@mean
        wo = scale*out@v.T
    route = np.zeros(64) if embed_delta is None else embed_delta[11]
    patch = make_delta(host,route,(wi,bi,wo))
    return patch,dict(temperature=scale,units=units,train_rows=n)
