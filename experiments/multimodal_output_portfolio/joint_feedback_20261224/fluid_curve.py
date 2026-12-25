"""Use conditional curvature of the four delivery losses to tighten inter-date bounds."""
from fluid import (np, WIDTH, CENTER, BASE, ALPHA, der, inverse, utility, require, linbound, link)


def bounds(p):
    h = p.c+np.maximum(0.,p.jac).sum(-1)
    l = p.c+np.minimum(0.,p.jac).sum(-1)
    l[:,:,0] = np.maximum(l[:,:,0],p.book.base+ALPHA*np.minimum(0.,p.book.tilt.min(-1)))
    high = np.maximum(h*h,l*l)
    low = np.maximum(0.,np.maximum(l,-h))**2
    high[:,:,0] = -np.log(l[:,:,0])
    low[:,:,0] = -np.log(h[:,:,0])
    return low/p.book.scale,high/p.book.scale,l[:,:,0]


def factor(x,b):
    return np.hypot(x-CENTER,WIDTH)-b*(x-CENTER)


def credit(obj,x,tau):
    p = obj.p
    low,high,pmin = bounds(p)
    state = p.c+np.einsum("ntmk,nk->ntm",p.jac,x[p.map])
    pr = state[:,:,0]
    v = state**2
    v[:,:,0] = -np.log(pr)
    e = v/p.book.scale
    largest = e.max(-1)
    y = 1.-e.sum(-1)/8.-largest/2.-p.fee
    value,vals = obj.reduce(y)
    require(np.all(e>=low-2.e-10) and np.all(e<=high+2.e-10), "loss interval")
    lmb = (e==largest[...,None]).astype(float) if not tau else np.exp(np.maximum(-745.,(e-largest[...,None])/tau))
    lmb /= lmb.sum(-1,keepdims=True)
    delta = .5*np.maximum(0.,largest-(lmb*e).sum(-1))
    coeff = .125+.5*lmb
    # The log ratio uses a linear, not exponential, bound in |log r| for r<1.
    D = coeff[:,:,0]*(2.+np.maximum(0.,np.log(pr/pmin)))/p.book.scale[0]
    D += (coeff[:,:,1:]*(np.sqrt(high[:,:,1:])+np.sqrt(e[:,:,1:]))**2).sum(-1)
    D += .5*np.maximum(0.,high.max(-1)-(lmb*low).sum(-1))
    require(D.min()>0., "positive budget")
    b = obj.beta_row
    fmax = np.maximum(factor(p.low,b),factor(p.high,b))
    dy = der(y,b)
    allowance = b*WIDTH**2/(2.*fmax**3)
    theta = 1.e-4
    radius = dy*(allowance+(1.-theta)/(D*der(p.low,b)**2))
    error = dy*(delta+(1./theta-1.)*delta**2/D)
    return value,vals,radius,error


def transition(v,l,h,pa,ch,r,e,floor):
    # F=U_pa o inv(U_ch). Bound its signed second derivative across the interval.
    c = np.clip(CENTER+ch*WIDTH/np.sqrt(1.-ch*ch),l,h)
    fmin = factor(c,ch)
    fmax = np.maximum(factor(l,ch),factor(h,ch))
    sec = (ch-pa)*WIDTH**2/(2.*np.where(ch>pa,fmin,fmax)**3)
    slope = der(v,pa)/der(v,ch)
    lips = np.maximum(der(l,pa)/der(l,ch),der(h,pa)/der(h,ch))
    left = slope*r-sec
    # If curvature is insufficient, retain the proposed allowance by paying the
    # largest possible squared movement. An independent endpoint inequality can be tighter.
    out = np.maximum(left/(lips*lips),floor)
    width = np.maximum(utility(h,ch)-utility(v,ch),utility(v,ch)-utility(l,ch))
    deficit = np.maximum(0.,out*lips*lips-left)*width**2
    _,slack = link(v,l,h,pa,ch,False)
    ref = slack+out*np.maximum(utility(v,pa)-utility(l,pa),utility(h,pa)-utility(v,pa))**2
    charge = np.minimum(deficit,ref)
    return out,slope*e+charge,charge


def propagate(obj,vals,radius,error,floor):
    l=obj.l
    contributions = []
    terms = []
    def aggregate(g,row,t):
        return np.bincount(g,weights=row)/l.size[t]
    for t in reversed(range(4)):
        g = l.tree.raw[t]
        dl = aggregate(g,1./np.maximum(1.e-300,radius[:,t]),t)
        prob = aggregate(g,(radius[:,t]<=0.).astype(float),t)
        cost = aggregate(g,error[:,t],t)
        if t<3:
            j = l.tree.raw[t+1]
            dl += (3-t)*aggregate(g,1./np.maximum(1.e-300,r[j]),t)
            prob += aggregate(g,(r[j]<=0.).astype(float),t)
            cost += (3-t)*aggregate(g,e[j],t)
        pooled = np.where(prob>0.,0.,(4.-t)/dl)
        cost /= (4.-t)
        r,e,bill = transition(vals[t],obj.vlo[t],obj.vhi[t],obj.parent[t],obj.beta[t],
                              pooled,cost,0. if t==0 else floor)
        terms.append(dict(nodes=len(r),positive=int((r>0.).sum()),fail=int((bill>1.e-18).sum()),
                          maximum=float(bill.max()),minimum=float(pooled.min())))
        contributions.append(bill)
    return float(e@l.root),terms[::-1]


def tighten(obj,x,tau):
    value,vals,radius,error = credit(obj,x,tau)
    t,g = obj.calc(x,0.)
    # Use the actual reward for the adjoint and the same choice of max weights as for the allowance.
    if tau:
        p = obj.p
        state = p.c+np.einsum("ntmk,nk->ntm",p.jac,x[p.map])
        e = state**2
        e[:,:,0] = -np.log(state[:,:,0])
        e /= p.book.scale
        top = e.max(-1)
        y = 1.-e.sum(-1)/8.-top/2.-p.fee
        w = np.exp(np.maximum(-745.,(e-top[...,None])/tau))
        w /= w.sum(-1,keepdims=True)
        direct = obj.backward(vals)[0]*der(y,obj.beta_row)
        de = 2*state
        de[:,:,0] = -1./state[:,:,0]
        scale = -(.125+.5*w)*direct[...,None]*de/p.book.scale
        per = np.einsum("ntm,ntmk->nk",scale,p.jac)
        g = np.bincount(p.map.ravel(),per.ravel(),minlength=p.n)
    require(abs(t-value)<1.e-12, "mixed pricing")
    delta,residual,dual=linbound(g,x,obj.p.A,obj.p.b)
    options=[]
    for floor in (0.,.0001,.001,.005,.01,.02,.04,.08,.16):
        slack,steps=propagate(obj,vals,radius,error,floor)
        options.append((slack,floor,steps))
    charge,floor,steps=min(options,key=lambda a:a[0])
    margin=2.e-10
    upper=float(inverse(value+charge+delta+margin,BASE))
    actual=float(inverse(value,BASE))
    return dict(bound=upper,value=actual,gap=upper-actual,discounted=value,linear=delta,charge=charge,
                stages=steps,dual=dual.tolist(),dual_residual=residual,floor=floor,temperature=tau,pad=margin)
