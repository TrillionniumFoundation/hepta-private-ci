"""Cross-check derivatives, ordering, inverse calibration and network gradients."""
from learn import *
from scipy.integrate import quad

def main():
    e=Engine()
    rng=np.random.default_rng(12462)
    exact_errors=np.zeros(6)
    derivatives=np.zeros(4)
    all_orders=[]
    integral=0.
    slope=0.
    x=np.r_[0.,1.e-4,np.linspace(.005,2.,409)]
    for m in np.geomspace(1.,10.,29):
        h=Priced(m)
        a=h.forces(x,True)
        dv=1.e-4*m
        v,u,w,z=[Priced(t).forces(x)[:,:4] for t in (m-2*dv,m-dv,m+dv,m+2*dv)]
        fd=(v-8*u+8*w-z)/(12*dv)
        derivatives=np.maximum(derivatives,abs(a[:,4:]-fd).max(0))
        p=e.prepare(np.array([np.log(m)]))
        fast=np.concatenate(e.call(x[:,None],p)[:3],axis=2)[:,0,:]
        assert np.max(abs(fast-np.concatenate(e.at(x[:,None],p),axis=2)[:,0,:]))<1e-13
        exact_errors=np.maximum(exact_errors,abs(a[:,:6]*[1,1,1,1,m,m]-fast).max(0))
        # Independent density integration, holding log-distance fixed.
        H=h.h
        y=.32
        f=lambda t:y*np.exp(-.5*(y/(H.sigma*np.sqrt(t))+H.a*H.sigma*np.sqrt(t))**2)/(H.sigma*t*np.sqrt(2*np.pi*t))
        loss,err=quad(lambda t:(1-h.q*np.exp(-H.R*t))*f(t)/(1-h.q),0,m,
                      epsabs=1e-13,epsrel=1e-13)
        integral=max(integral,abs(loss-h.forces(y)[1]))
        assert H._taylor[0]>0 and h.minimum_alpha<.9
        v=Priced(m+dv).h.B;u=Priced(m-dv).h.B
        slope=max(slope,abs(h.dB-(v-u)/(2*dv)))
        all_orders.append([risk(m,x[2:],R) for R in (.085,.09,.11,.16,.22)])
    increasing=np.min(np.diff(all_orders,axis=0))
    decreasing=np.max(np.diff(all_orders,axis=1))
    assert increasing>0 and decreasing<0
    assert derivatives.max()<2e-9 and exact_errors.max()<2e-6 and slope<1.e-8
    assert integral<1e-13
    inv={}
    for x0 in (.01,.04,.16,.32,.64,1.28):
        inv[str(x0)]=[]
        for m in (1.1,2.,5.,9.9):
            target=risk(m,x0)
            m1,B,cond=recover(x0,target)
            inv[str(x0)].append([m,float(target),m1-m,B,cond])
            assert abs(m1-m)<1e-7
    for x0,t in [(0,1.),(.32,.99)]:
        try:recover(x0,t)
        except ValueError:pass
        else:raise AssertionError("accepted a non-identifiable or infeasible target")
    X=rng.normal(size=(7,14,5))
    y=rng.integers(0,10,len(X))
    checks={}
    for mode in MODES:
        p=init(5,4,19,mode)
        for k in ('term','strength'):
            if k in p:p[k]+=rng.normal(size=4)
        z,back,hits=run(e,X,p,mode)
        eta=softmax(z,axis=1)
        eta[np.arange(len(y)),y]-=1
        grads=back(eta/len(y))
        errors={}
        for k,g in grads.items():
            ds=2.e-5
            maximum=0.;absolute=0.
            for i in np.ndindex(g.shape):
                old=p[k][i]
                vals=[]
                for sign in (-1.,1.):
                    p[k][i]=old+ds*sign
                    vals.append(experiment.ce(run(e,X,p,mode)[0],y))
                p[k][i]=old
                d=(vals[1]-vals[0])/(2*ds)
                maximum=max(maximum,abs(d-g[i]))
                absolute=max(absolute,abs(g[i]))
            assert maximum<1e-7,(k,maximum)
            errors[k]=[maximum,absolute]
        oracle=run(e,X,p,mode,exact=True)[0]
        checks[mode]=dict(gradient=errors,exact=float(abs(oracle-z).max()),down=int(hits.sum()))
        assert abs(oracle-z).max()<1e-5
    return dict(grid_order=[float(increasing),float(decreasing)],density=integral,
                analytic_m_derivative=derivatives.tolist(),dB=slope,fast_error=exact_errors.tolist(),
                inverse=inv,network=checks)
if __name__=="__main__":
    print(json.dumps(main(),indent=2,allow_nan=False))
