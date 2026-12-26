"""Compile structural cuts without a law, payoff or labels. A successful fit must still replay."""
import numpy as np

from ..causal.tree import END, cut, expand, observe
from ..reproduce import require


def design(ctx,actor,public):
    original,_ = expand(ctx,actor,public)
    rows,targets = [],[]
    network = actor.network
    def visit(state,node):
        a,children = node
        scores = actor.predict(public,state)["q"]
        allowed = ctx.legal(public,state)
        mass,bank,pub = actor.represent(public,state)
        x = np.tanh(network["w1"] @ np.r_[pub,mass,bank]+network["b1"])
        q = np.asarray(scores[1:4])
        require(np.array_equal(q,(network["w2"]@x+network["b2"])[:3]),"state alignment")
        rows.append(np.r_[x,1.])
        ends = [k for k in END if allowed[k]]
        proposal = cut(node)[0]
        if (a not in END and ends and
                proposal==max(ends,key=scores.__getitem__)):
            targets.append(np.minimum(0.,scores[proposal]-1/1024-q))
            return proposal,()
        targets.append(np.zeros(3))
        _,states = observe(ctx,public,state,a)
        return a,tuple(visit(s,n) for s,n in zip(states,children,strict=True))
    target = visit(ctx.initial(public),original)
    return original,target,np.array(rows),np.array(targets)


def project(v,radius):
    require(v.shape==(3,49) and np.isfinite(v).all() and radius>0,"delta")
    bound = float(radius)*.999999
    n = float(np.linalg.norm(v))
    return v if n<=bound else v*(bound/n)


def solve(x,d,radius,method):
    require(x.ndim==2 and x.shape[1]==49 and d.shape==(len(x),3) and len(x)>0 and
            np.isfinite(x).all() and np.isfinite(d).all(),"design")
    if method=="direct":
        v = np.linalg.lstsq(x,d,rcond=1.e-12)[0].T
        return project(v,radius)
    if method=="bias":
        v = np.zeros((3,49))
        v[:,-1] = d.mean(0)
        return project(v,radius)
    if method!="adam":
        raise ValueError("method")
    best = v = np.zeros((3,49))
    loss = float(np.square(d).mean())
    first,second = np.zeros_like(v),np.zeros_like(v)
    residual = -d
    for step in range(1,257):
        g = (2./d.size)*(residual.T@x)
        first = .9*first+.1*g
        second = .999*second+.001*np.square(g)
        v = project(v-.01*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1.e-8),radius)
        residual = x@v.T-d
        value = float(np.square(residual).mean())
        if value<loss:
            best,loss = v,value
    return best
