"""One-parameter least squares on actual quoted boundaries, including endogenous load."""
import numpy as np
from .kernel import Moving


def reprice(c,kappa):
    return Moving(c.p,c.lam,c.t.sigma,kappa,c.dual)


def edit(c,V,L,target,weights,box):
    """Fit one shared kappa. Endpoints belong to the same admissible component."""
    V,L,target,weights=np.broadcast_arrays(*map(lambda v:np.asarray(v,float),(V,L,target,weights)))
    if not (np.all(np.isfinite(V+L+target+weights)) and np.all(V>0) and
            np.all(L>0) and np.all(weights>=0) and np.any(weights>0)):
        raise ValueError("Invalid observations")
    l,h=box
    if not 0<=l<h:
        raise ValueError("Empty kappa box")
    left,right=reprice(c,l),reprice(c,h)
    mu=c.db/c.b**2
    d0=1/c.b+mu*c.kappa
    base=L/d0
    a=V+(mu-1)*base
    norm=np.sum(weights*a*a)
    if norm<=0:
        raise ValueError("Boundary observation is constant on this direction")
    zlo,zhi=l*left.B,h*right.B
    zhat=np.sum(weights*a*(target-base))/norm
    z=np.clip(zhat,zlo,zhi)
    kappa=np.clip(d0*z/(1+(mu-1)*z),l,h)
    check=reprice(c,kappa)
    fitted=check.B*(L+kappa*V)
    assert np.allclose(fitted,base+a*z,atol=1.e-10,rtol=1.e-12)
    grad=d0/(1+(mu-1)*z)**2*weights*a/norm
    if zhat==zlo or zhat==zhi:
        grad=None
    elif zhat!=z:
        grad=np.zeros_like(grad)
    return float(kappa),fitted,grad


def validate():
    from scipy.optimize import minimize_scalar
    rng=np.random.default_rng(1213)
    v=rng.uniform(85.,210.,65)
    l=rng.uniform(.7,1.4,65)
    w=rng.uniform(.2,1.,65)
    rows=[]
    for dual in [False,True]:
        c=Moving(dual=dual)
        box=(.001,.008)
        a,b=[reprice(c,k) for k in box]
        x=np.array([-.15,-.02,.02,.3,.5,1.0])
        def bank(p):
            return p.values(p.b*np.exp(x),1.)[:4]/p.b
        pa,pb=bank(a),bank(b)
        errs=[]
        for k in np.linspace(*box,17):
            pk=reprice(c,k)
            u=(k-box[0])/(box[1]-box[0])
            errs.append(abs(bank(pk)-((1-u)*pa+u*pb)).max())
        gold=c.B*(l+c.kappa*v)
        clean,_,_=edit(c,v,l,gold,w,box)
        target=gold+rng.normal(0.,4.,len(v))
        khat,fit,g=edit(c,v,l,target,w,box)
        def loss(k):
            p=reprice(c,k)
            return np.sum(w*(p.B*(l+k*v)-target)**2)
        opt=minimize_scalar(loss,bounds=box,method="bounded",options={"xatol":1.e-15})
        impulse=np.zeros(len(v))
        impulse[7]=.001
        slope=(edit(c,v,l,target+impulse,w,box)[0]-edit(c,v,l,target-impulse,w,box)[0])/.002
        clipped=edit(c,v,l,gold+1.e3,w,box)[0]
        assert max(errs)<2.e-12 and abs(clean-c.kappa)<1.e-13
        assert abs(khat-opt.x)<1.e-8 and abs(slope-g[7])<1.e-12 and abs(clipped-box[1])<1.e-12
        rows.append(dict(dual=dual,n=len(v),bank_max=float(max(errs)),clean=clean,
                         noisy=khat,optimizer=float(opt.x),derivative_error=float(abs(slope-g[7])),
                         weighted_sse=float(np.sum(w*(fit-target)**2)),clip=clipped))
    return rows


if __name__=="__main__":
    import json
    print(json.dumps(validate(),indent=2,allow_nan=False))
