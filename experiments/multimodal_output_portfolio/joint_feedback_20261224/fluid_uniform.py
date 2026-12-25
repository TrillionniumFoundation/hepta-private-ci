"""Sufficient concavity over the whole spending polytope, independent of the fitted pivot."""
from fluid import (np, BASE, WIDTH, CENTER, der, require)
from fluid_curve import factor, bounds


def all_credits(obj):
    p = obj.p
    low,high,pmin = bounds(p)
    pmax = p.c[:,:,0]+np.maximum(0.,p.jac[:,:,0]).sum(-1)
    D = 4.*high
    D[:,:,0] = (2.+np.log(pmax/pmin))/p.book.scale[0]
    # If k attains the maximum error then high_k >= max_i low_i. k is a permissible
    # pivot for the supporting affine form. A tie can be split by convex combination.
    possible = high>=low.max(-1,keepdims=True)-1.e-12
    delta = high.max(-1,keepdims=True)-low
    budget = D.sum(-1)/8.+np.where(possible,D+delta,-np.inf).max(-1)/2.
    b=obj.beta_row
    fmax=np.maximum(factor(p.low,b),factor(p.high,b))
    grad=der(p.high,b)
    return grad*(b*WIDTH**2/(2.*fmax**3)+1./(budget*der(p.low,b)**2))


def uniform(obj):
    l=obj.l
    terminal=all_credits(obj)
    require(terminal.min()>0., "positive delivery curvature")
    stages = []
    for t in reversed(range(4)):
        g=l.tree.raw[t]
        def reciprocal(r):
            return np.bincount(g,weights=1./np.maximum(1.e-250,r))/l.size[t]
        denom = reciprocal(terminal[:,t])
        if t<3:
            denom += (3.-t)*reciprocal(out[l.tree.raw[t+1]])
        radius = (4.-t)/denom
        lo,hi,p,c = obj.vlo[t],obj.vhi[t],obj.parent[t],obj.beta[t]
        a=der(lo,p)/der(lo,c)
        b=der(hi,p)/der(hi,c)
        mmin,mmax = np.minimum(a,b),np.maximum(a,b)
        near = np.clip(CENTER+c*WIDTH/np.sqrt(1.-c*c),lo,hi)
        fmin = factor(near,c)
        fmax = np.maximum(factor(lo,c),factor(hi,c))
        k = (c-p)*WIDTH**2/(2.*np.where(c>p,fmin,fmax)**3)
        difference = mmin*radius-k
        out = np.maximum(0.,difference)/mmax**2
        stages.append(dict(n=len(out),minimum=float(difference.min()),failed=int((difference<=0.).sum()),
                           min_input=float(radius.min()),min_output=float(out.min()),
                           positive_curvature=int((k>0.).sum()),
                           ratio=float(np.max(np.maximum(k,0.)/(mmin*radius)))))
    passed = all(s["minimum"]>1.e-10 for s in stages)
    return dict(min_terminal=float(terminal.min()),passed=passed,stages=stages[::-1])
