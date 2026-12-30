"""A sensitivity-optimal calibration measurement for the maturity of a pasted contract."""
from contract import *
from scipy.optimize import minimize_scalar
import json

def brackets(m):
    h=Priced(m).h
    s=h.s
    return tuple(.5*s*(np.hypot(h.a*s,2*np.sqrt(i))-h.a*s) for i in (1.,3.))

def optimum(m):
    obj=Priced(m)
    bounds=brackets(m)
    r=minimize_scalar(lambda x:-obj.forces(x)[-1],method="bounded",bounds=bounds,
                      options={"xatol":1e-11})
    assert r.success and bounds[0]<r.x<bounds[1]
    assert abs(obj.forces(r.x,True)[-1])<2.e-7
    return r.x,-r.fun

def experiment():
    # Fix one global minimax design without access to a particular cell.
    grid=np.geomspace(1.,10.,41)
    objects=[Priced(m) for m in grid]
    peaks=[optimum(m) for m in grid]
    pm=np.array(peaks)[:,1]
    def worst(x):
        return np.min([obj.forces(x)[-1]/top for obj,top in zip(objects,pm)])
    uni=minimize_scalar(lambda x:-worst(x),method="bounded",bounds=(.15,1.55))
    assert uni.success
    sites={"near":.01,"rest":.32,"far":1.28,"robust":uni.x}
    # Invert a monotone table with a disjoint maturity grid plus separate midpoint test cases.
    ms=np.linspace(1,10,1025)
    true=np.geomspace(1.02,9.95,40)
    rng=np.random.default_rng(3672)
    noise=rng.normal(0.,1.e-3,(len(true),4000))
    A=np.array(list(sites.values()))
    responses=np.array([risk(m,A) for m in ms])
    targets=np.array([risk(m,A) for m in true])
    assert np.all(np.diff(responses,axis=0)>0)
    def compare(readings,j):
        values=responses[:,j]
        outside=(readings<values[0]) | (readings>values[-1])
        est=np.interp(readings,values,ms)
        err=abs(est-true[:,None])
        return dict(mean=err.mean(),median=np.median(err),q95=np.quantile(err,.95),
                    worst_mean=err.mean(1).max(),out_of_range=outside.mean())
    stats={}
    for j,(key,x) in enumerate(sites.items()):
        t=targets[:,j,None]
        stats[key]=dict(x=x,min_relative_sensitivity=worst(x),
                        clean=compare(t,j),noise=compare(t+noise,j),
                        q8=compare(np.rint(255*t)/255,j),
                        q12=compare(np.rint(4095*t)/4095,j))
    return dict(seeds=[3672],m_grid=grid.tolist(),peaks=peaks,sites=stats)
if __name__=="__main__":
    print(json.dumps(experiment(),indent=2,allow_nan=False))
