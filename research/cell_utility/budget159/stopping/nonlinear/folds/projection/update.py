"""Closed update and an exact RMS backward pass for one frozen-key residual block."""
import numpy as np

STEPS = (1,2,4,8,16,32,64)
METHODS = ("raw","head","direct","bp","protected_direct","protected_bp")


def need(ok):
    if not ok:
        raise ValueError("invalid projection input or replay")


def rms(h):
    return np.sqrt((h*h).mean(axis=-1,keepdims=True)+1e-5)


def null_basis(anchors):
    _,s,r = np.linalg.svd(anchors,full_matrices=True)
    rank = int((s>max(anchors.shape)*s[0]*np.finfo(float).eps).sum())
    z = r[rank:].T.copy()
    need(z.shape[1] and np.max(np.abs(anchors@z))<1e-10)
    return z


def ridge(x,y):
    g = x.T@x
    weight = .01*np.trace(g)/len(g)
    need(weight>0)
    return np.linalg.solve(g+weight*np.eye(len(g)), x.T@y)


def direct(x,h,labels,vectors):
    c = vectors-vectors.mean(axis=1,keepdims=True)
    scale = rms(h)
    target = 4*(labels-labels.mean(axis=1,keepdims=True))-h@c/scale
    w = ridge(x/scale,target)
    delta = w@np.linalg.pinv(c,rcond=1e-12)
    need(np.max(np.abs(delta@c-w)) < 1e-8)
    return delta


def logprobs(z):
    a = z-z.max(axis=1,keepdims=True)
    return a-np.log(np.exp(a).sum(axis=1,keepdims=True))


def objective(x,h,labels,vectors,change):
    states = h+x@change
    norm = rms(states)
    a = states/norm
    logp = logprobs(a@vectors)
    loss = -np.sum(logp*labels)/len(x)
    back = ((np.exp(logp)-labels)@vectors.T)/len(x)
    grad = x.T@((back-a*np.mean(back*a,axis=1,keepdims=True))/norm)
    return loss,grad


def candidates(method,x,h,y,vectors,basis):
    need(method in METHODS and len(x)==len(h)==len(y)>0)
    if method=="raw":
        yield 0,np.zeros((x.shape[1],h.shape[1]))
        return
    labels = np.eye(vectors.shape[1])[y]
    if method=="head":
        yield 1,ridge(x,labels)
        return
    guard = method.startswith("protected_")
    if guard:
        x = x@basis
    def lift(v):
        return basis@v if guard else v.copy()
    if method.endswith("direct"):
        yield 1,lift(direct(x,h,labels,vectors))
        return
    params = np.zeros((x.shape[1],h.shape[1]))
    m = np.zeros_like(params)
    v = np.zeros_like(params)
    for j in range(1,65):
        _,g = objective(x,h,labels,vectors,params)
        m = .9*m+.1*g
        v = .999*v+.001*g*g
        params -= .005*(m/(1-.9**j))/(np.sqrt(v/(1-.999**j))+1e-8)
        if j in STEPS:
            yield j,lift(params)


def predict(method,x,h,vectors,change):
    # Every candidate shares the same positive RMS denominator per row.
    return (x@change if method=="head" else (h+x@change)@vectors).argmax(axis=1)
