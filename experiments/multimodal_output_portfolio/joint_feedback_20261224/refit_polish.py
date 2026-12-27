"""Refine a minimum-distance policy and use the exact quadratic remainder for an upper bound."""
import numpy as np
from scipy.optimize import minimize,nnls,root
from resource_opt import require


def rows(t,x,floor):
    v,nu,d,q,g,_=t.assess(x)
    # Choose one active worst head for each event. At ties this is a supergradient.
    dq=g[np.arange(t.n),q.argmin(1)]
    jac=np.vstack((np.einsum('n,nij->ij',t.w,g),d+nu@dq/2))/t.scale[:,None]
    return np.r_[t.B-t.A@x,x-t.lower,t.upper-x,
                 (np.r_[t.w@q,v]-t.ref)/t.scale-floor],np.vstack(
                 [-t.A,np.eye(t.d),-np.eye(t.d),jac])


def bound(t,x,floor):
    # For every multiplier p >= 0 the primal improvement is at most
    # p @ slack + ||-2(x-anchor)+J.T@p||^2/4, dropping all other constraints.
    h,j=rows(t,x,floor)
    residual=2*(x-t.anchor)
    best=np.inf
    subset=None
    for eps in (1e-9,1e-8,1e-7,1e-6,1e-5):
        active=np.flatnonzero(h<eps)
        try:
            p,_=nnls(j[active].T,residual,maxiter=500)
        except RuntimeError:
            continue
        d=j[active].T@p-residual
        gap=float(np.maximum(h[active],0.)@p+d@d/4)
        if gap<best and gap>=-1.e-9:
            best=max(0.,gap)
            subset=active[p>0.],p[p>0.]
    return best,subset


def improve(t,x,floor):
    k=np.flatnonzero(t.upper>t.lower)
    def unpack(w):
        z=t.lower.copy()
        z[k]=w
        return z
    def loss(y):
        r=y-t.anchor[k]
        return r@r,2*r
    original=loss(x[k])[0]
    best=x.copy()
    gap,mode=bound(t,best,floor)
    for gain in (1.,100.,.01):
        def fun(y):
            return rows(t,unpack(y),floor)[0]
        def jac(y):
            return rows(t,unpack(y),floor)[1][:,k]
        r=minimize(lambda y:(gain*loss(y)[0],gain*loss(y)[1]),best[k],jac=True,
               method='SLSQP',constraints=[dict(type='ineq',fun=fun,jac=jac)],
               options=dict(maxiter=220,ftol=2.e-14,disp=False))
        points=[t.repair_cone(unpack(r.x))]
        for z in (best,points[0]):
            _,pair=bound(t,z,floor)
            if pair is None:
                continue
            active,p=pair
            select=(np.abs(jac(z[k])[active]).max(1)>1.e-12)
            active,p=active[select],p[select]
            def kkt(v):
                y,w=v[:len(k)],v[len(k):]
                return np.r_[loss(y)[1]-jac(y)[active].T@w,fun(y)[active]]
            if len(active):
                opt=root(kkt,np.r_[z[k],p],options={'xtol':1e-11})
                if np.isfinite(opt.x).all():
                    points.append(t.repair_cone(unpack(opt.x[:len(k)])))
        for y in points:
            if t.gains(y).min()<floor-1.e-10 or loss(y[k])[0]>original+1.e-5:
                continue
            upper,_=bound(t,y,floor)
            if upper<gap or t.gains(best).min()<floor-1.e-10:
                best,gap=y,upper
        if gap<1.e-8 and t.gains(best).min()>=floor-1.e-10:
            break
    return best,gap


def polish(root,receipt,original,old,dest,report):
    from refit_train import VIEWS,build,write,digest
    import json
    data=json.loads(old.read_bytes())
    require(digest(receipt)==data['source'],'binding')
    dest.mkdir(mode=0o700)
    for i,r in enumerate(data['rows']):
        raw=original/f'{i}.npz'
        require(digest(raw)==r['file'],'models')
        train=root/f'{i}.npz'
        require(digest(train)==json.loads(receipt.read_bytes())['files'][i][0],'features')
        with np.load(raw,allow_pickle=False) as z:
            models={k:z[k] for k in z.files}
        with np.load(train,allow_pickle=False) as d:
            for k in VIEWS:
                a=r['views'][k]
                sub=a['solver']['near']
                t=build(d['q'],d['w'],d,models['anchor'],k,'open',0.)
                x=models[k+'_near']
                floor=sub['floor']
                y=x.copy()
                gap,_=bound(t,x,floor)
                if min(gap,sub['gap'])>1.e-7 or t.gains(x).min()<floor-1.e-10:
                    y,gap=improve(t,x,floor)
                if gap<sub['gap'] and t.gains(y).min()>=floor-1.e-10:
                    for key in (('near',) if a['active'] else ('near','locked')):
                        models[k+'_'+key]=y.copy()
                        level=float(t.gains(y).min())
                        a['solver'][key].update(gap=float(gap),primary=level,
                             slack=level-floor,value=-float(np.square(y-t.anchor).sum()),quadratic=True)
                        a['metrics'][key].update(ce=float(t.vector(y)[4]),minimum=level)
                print(i,k,sub['gap'],sub['slack'],flush=True)
        path=dest/f'{i}.npz'
        with path.open('xb') as f:
            np.savez(f,**models)
        r['file']=digest(path)
    data['initial']=digest(old)
    write(report,data)
