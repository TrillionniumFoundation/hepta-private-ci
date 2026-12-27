"""Train-only numeric routines. Eval rows never enter these functions."""
import numpy as np
from circuit import Network
from data import check

def prob(z):
    e=np.exp(z-z.max(1,keepdims=True))
    return e/e.sum(1,keepdims=True)

def random_like(model,seed):
    rng=np.random.default_rng(seed)
    m=model.clone()
    for w,b in zip(m.W,m.b):
        lim=1./np.sqrt(w.shape[1])
        w[:]=rng.uniform(-lim,lim,w.shape)
        b[:]=rng.uniform(-lim,lim,b.shape)
    return m

def backward(model,x,y):
    nodes=model.states(x)
    g=prob(nodes[-1])
    g[np.arange(len(y)),y]-=1
    g/=len(y)
    d=[]
    for j in range(len(model.W)-1,-1,-1):
        h=nodes[j]
        d.append([g.T@h,g.sum(0)])
        if j>0:
            g=g@model.W[j]
            if model.act=='relu':
                g*=h>0
            if model.act=='tanh':
                g*=1-h*h
            if model.act=='sigmoid':
                g*=h*(1-h)
    return [v for pair in reversed(d) for v in pair]

def bp(model,x,y):
    check(len(y)==len(x)==32,'rows')
    net=model.clone()
    tensors=[v for p in zip(net.W,net.b) for v in p]
    a,b=[[np.zeros_like(w) for w in tensors] for _ in range(2)]
    out={}
    for step in range(1,201):
        grad=backward(net,x,y)
        first=.003/(1-.9**step)
        second=np.sqrt(1.-.999**step)
        for w,u,v,g in zip(tensors,a,b,grad,strict=True):
            u*=.9
            u+=.1*g
            v*=.999
            v+=.001*(g*g)
            w-=first*u/(np.sqrt(v)/second+1.e-8)
        if step in (10,200):
            out[step]=net.clone().validate()
    return out

def head(model,x,y):
    check(len(x)==len(y)==32,'rows')
    z=model.states(x)
    h=np.column_stack((z[-2],np.ones(32)))
    s=np.linalg.norm(h,'fro')/np.sqrt(32.)
    a=h/s
    t=np.log(3.)*(2*y-1)-(z[-1][:,1]-z[-1][:,0])
    m=np.eye(h.shape[1])+a.T@a/32
    rhs=a.T@t/32
    u=np.linalg.solve(m,rhs)
    v=np.zeros_like(u)
    for _ in range(64):
        v-=.5*(v+a.T@(a@v-t)/32)
    def apply(d):
        net=model.clone()
        net.W[-1]+=np.outer([-1.,1.],d[:-1]/(2*s))
        net.b[-1]+=np.array([-1.,1.])*d[-1]/(2*s)
        return net.validate()
    return apply(u),apply(v),{
        'scaled_weight_error':float(np.max(abs(u-v))),
        'gradient_residual':float(np.linalg.norm(m@v-rhs)),
        'condition':float(np.linalg.cond(m)),
        'updates':int(2*h.shape[1])}

def transport(model,features,seed):
    """Exact signed input permutation, holding class numbering constant."""
    rng=np.random.default_rng(seed)
    order=rng.permutation(features)
    sign=rng.choice([-1.,1.],features)
    moved=model.clone()
    moved.W[0]=moved.W[0][:,order]*sign
    return moved,order,sign
