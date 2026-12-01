"""Out-of-donor check of a fixed-horizon path law with frozen timing and voltage heads."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from stopped_voltage import FILES, Likelihood, coordinates, read, survival, LOG2PI
from weighted_endpoints import compare

RAT=("history_epfl.json.gz","78231083369073afc94e28203e496c9e9d392433b49dc5fda9322d8a6eccc0f2")

def normalizer(x0, mu_t,mu_e, k_t,k_e, geo, horizon=20):
    """Integrate hit density in time and killed survivor density in the observed coordinate."""
    transform,jac=geo
    a_t, a_e=k_t*transform(x0),k_e*transform(x0)
    ls_t=survival(a_t,mu_t,horizon)
    ls_e=survival(a_e,mu_e,horizon)
    def hit(t):
        return a_t*np.exp(-.5*(LOG2PI+3*np.log(t)+(a_t+mu_t*t)**2/t))
    def endpoint(x):
        y=k_e*transform(x)
        return (np.exp(ls_t-ls_e-.5*(LOG2PI+np.log(horizon)+(y-a_e-mu_e*horizon)**2/horizon))*
                (-np.expm1(-2*a_e*y/horizon))*k_e*jac(x))
    observed=quad(hit,0,horizon,epsabs=1e-12)[0]+quad(endpoint,0,6,epsabs=1e-10,limit=160)[0]
    # Beyond the interpolation table transform and inverse need not be evaluated: the
    # conditional kernel is a truncated difference of Gaussian tails in Lamperti units.
    edge=k_e*transform(6.)
    sd=np.sqrt(horizon)
    far=np.exp(ls_t-ls_e)*(ndtr((a_e+mu_e*horizon-edge)/sd) -
        np.exp(-2*mu_e*a_e)*ndtr((-a_e+mu_e*horizon-edge)/sd))
    return float(observed+far)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    fits=json.loads(Path(__file__).with_name("results.json").read_text())
    data={k:read(args.data/n,s) for k,(n,s) in {**FILES,"rat":RAT}.items()}
    out={}
    for geom in ("flat","native_prices"):
        geo=coordinates(geom)
        ps=[np.array(fits[geom]["fits"][rate]["parameters"]) for rate in ("0.0","1.0")]
        out[geom]={}
        for name,w in data.items():
            if name=="train":continue
            t=Likelihood(w,geo,0.)
            joint=Likelihood(w,geo,1.)
            time, end_time=[t.contributions(p)[0] for p in ps]
            time_joint,end_joint=[joint.contributions(p)[0] for p in ps]
            paired=time+(end_joint-end_time)
            validate=~w.hit
            assert np.array_equal(paired[~validate],time[~validate])
            assert np.max(abs((paired-time)[validate]-(end_joint-end_time)[validate]))<1e-10
            res={}
            for key,j,ts,p in (("timing_head",time_joint,time,ps[0]),("endpoint_head",end_joint,end_time,ps[1]),("two_heads",paired,time,ps[0])):
                prob=-np.expm1(survival(t.start*p[0],w.design@p[1:],20.))
                by={}
                for d in np.unique(w.donor):
                    ix=w.donor==d
                    by[d]=[float(-j[ix].mean()),float(-ts[ix].mean()),float(prob[ix].sum()),int(w.hit[ix].sum())]
                res[key]=dict(joint_nll=float(-w.weights@j),time_nll=float(-w.weights@ts),
                    expected=float(prob.sum()),observed=int(w.hit.sum()),windows=len(w.t),donors=by)
            res["two_minus_endpoint_joint"]=compare(res["endpoint_head"]["donors"],res["two_heads"]["donors"],0)
            sample=np.linspace(0,len(w.t)-1,12,dtype=int)
            mass=[normalizer(w.x[i],w.design[i]@ps[0][1:],w.design[i]@ps[1][1:],ps[0][0],ps[1][0],geo) for i in sample]
            res["max_quadrature_mass_error"]=float(max(abs(np.array(mass)-1)))
            assert res["max_quadrature_mass_error"]<5e-7
            out[geom][name]=res
            print(geom,name,[(k,round(res[k]["joint_nll"],4),round(res[k]["time_nll"],4)) for k in ("timing_head","endpoint_head","two_heads")],res["two_minus_endpoint_joint"],res["max_quadrature_mass_error"],flush=True)
    args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
