"""A legal action defines half spaces in the three continuation rows."""
from fractions import Fraction as F
import numpy as np
from ..writeback.compile import project
from ..causal.tree import observe
from ..reproduce import require

MARGIN = 1./1024


def planes(ctx,actor,public,tree,hidden):
    a,b,rows = [],[],iter(hidden)
    def visit(state,node):
        h = next(rows)
        target,children = node
        legal = ctx.legal(public,state)
        require(legal[target],"unavailable target")
        scores = actor.predict(public,state)["q"]
        for j,on in enumerate(legal):
            if not on or j==target:
                continue
            v = np.zeros((3,49))
            if target in (1,2,3):
                v[target-1] += h
            if j in (1,2,3):
                v[j-1] -= h
            if np.any(v):
                a.append(v.ravel())
                b.append(scores[j]-scores[target]+MARGIN)
            else:
                require((scores[target],-target)>(scores[j],-j),"protected order")
        _,states = observe(ctx,public,state,target)
        for child,n in zip(states,children,strict=True):
            visit(child,n)
    visit(ctx.initial(public),tree)
    require(next(rows,None) is None and len(a)>0,"comparison count")
    return np.array(a),np.array(b)


def exclusion(a,b,lam,radius):
    """Exact arithmetic on binary64 inputs. The strict sign check must precede squaring."""
    require(np.isfinite(lam).all() and np.all(lam>=0) and radius>0,"dual")
    active = [(j,F(float(lam[j]))) for j in np.flatnonzero(lam)]
    left = sum(t*F(float(b[j])) for j,t in active)
    if left<=0:
        return False
    right = sum(sum(t*F(float(a[j,i])) for j,t in active)**2 for i in range(a.shape[1]))
    return left**2>F(radius)**2*right


def solve(a,b,radius,key):
    require(a.ndim==2 and a.shape==(len(b),147) and b.ndim==1 and len(b)>0 and
            np.isfinite(a).all() and np.isfinite(b).all() and radius>0,"bad planes")
    if key=="hinge":
        v = avg = var = np.zeros(147)
        best = v
        gap = np.maximum(0.,b)
        low = gap@gap
        for step in range(1,257):
            grad = (-2./len(b))*(a.T@gap)
            avg = .9*avg+.1*grad
            var = .999*var+.001*grad**2
            z = v-.01*(avg/(1-.9**step))/(np.sqrt(var/(1-.999**step))+1.e-8)
            v = project(z.reshape(3,49),radius).ravel()
            gap = np.maximum(0.,b-a@v)
            value = gap@gap
            if value<low:
                low,best = value,v
        return best.reshape(3,49),256,None
    require(key=="dual","method")
    norm2 = np.einsum('ij,ij->i',a,a)
    require(np.min(norm2)>0,"inactive row")
    lam = np.zeros(len(b))
    v = np.zeros(147)
    rejected = None
    for step in range(1,257):
        for j,x in enumerate(a):
            new = max(0.,lam[j]+(b[j]-x@v)/norm2[j])
            if new!=lam[j]:
                v += (new-lam[j])*x
                lam[j] = new
        v = a.T@lam
        now = project(v.reshape(3,49),radius)
        if np.max(b-a@now.ravel())<=MARGIN/2:
            break
        if b@lam>float(radius)*np.linalg.norm(v) and exclusion(a,b,lam,radius):
            rejected = lam.copy()
            break
    return now,step,rejected
