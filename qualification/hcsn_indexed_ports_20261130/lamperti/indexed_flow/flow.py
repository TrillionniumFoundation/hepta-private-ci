"""Random observed contract walls, coupled to ordinary physical Lamperti noise."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr,ndtri,log_ndtr,roots_hermitenorm
from scipy.stats import qmc

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from rollover_cell import RolloverCell


def conditional_hit(x,t,w,rho,mu):
    s=np.sqrt((1-rho**2)*t)
    m=x+mu*t+rho*np.sqrt(t)*w
    k=2*x/t
    r=np.exp(-k*m+.5*(k*s)**2+log_ndtr((m-k*s*s)/s))
    return ndtr(-m/s)+r,-k*r*rho*np.sqrt(t)


def pair(x,up,down,rho=-.55,mu=-.25,t=.5):
    s=np.sqrt((1-rho*rho)*t)
    m=x+mu*t+rho*np.sqrt(t)*up
    def integrand(y,kind):
        alive=np.exp(-.5*((y-m)/s)**2)/(s*np.sqrt(2*np.pi))*(-np.expm1(-2*x*y/t))
        hit,dh=conditional_hit(y,t,down,rho,mu)
        if kind==1:return alive*(1-hit)*(y-m)/s**2*rho*np.sqrt(t)
        if kind==2:return -alive*dh
        return alive*(1-hit)
    vals=[quad(lambda y:integrand(y,k),0,np.inf,epsabs=3.e-13,epsrel=3.e-13)[0] for k in range(3)]
    return 1-vals[0],-(vals[1]-vals[2])/(.20*np.sqrt(t))


def simulate(x,first,second,rho=-.55,mu=-.25,t=.5):
    vals=[]
    for seed in range(16):
        private=ndtri(qmc.Sobol(2,scramble=True,seed=81306+seed).random_base2(14))
        sd=np.sqrt((1-rho*rho)*t)
        y=x+mu*t+rho*np.sqrt(t)*first+sd*private[:,0]
        z=y+mu*t+rho*np.sqrt(t)*second+sd*private[:,1]
        upper1=-np.expm1(-2*x*np.maximum(y,0)/t)
        upper2=-np.expm1(-2*np.maximum(y,0)*np.maximum(z,0)/t)
        vals.append(np.mean(1-upper1*upper2))
    return dict(mean=float(np.mean(vals)),batch_se=float(np.std(vals,ddof=1)/np.sqrt(len(vals))),replicates=vals)


def main(pricing):
    spec=importlib.util.spec_from_file_location('relative_finance',pricing)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    sig,nu,g,rho_fin=.23,.2,.015,.25
    rel=np.sqrt(sig**2+nu**2-2*sig*nu*rho_fin)
    pr=mod.Prices(mod.Contract(r=.08-g,sigma=rel))
    cell=RolloverCell(pr);start=cell.coordinate(.35)
    rows=[]
    for u in [1.5,-1.5]:
        val,dm=pair(start,u,-u)
        eps=1.e-5
        du=eps/(nu*np.sqrt(.5))
        fd=(pair(start,u+du,-u-du)[0]-pair(start,u-du,-u+du)[0])/(2*eps)
        sim=simulate(start,u,-u)
        assert abs(val-sim['mean'])<1.e-4 and abs(dm-fd)<5.e-8
        walls=pr.boundary*np.exp([0,(g-.5*nu**2)*.5+nu*np.sqrt(.5)*u,(g-.5*nu**2)])
        rows.append(dict(increments=[u,-u],walls=walls.tolist(),two_window_hit=val,d_mid_logwall=dm,finite_difference=fd,simulation=sim))
    nodes,weights=roots_hermitenorm(40)
    mixture=sum(w*pair(start,v/np.sqrt(2),-v/np.sqrt(2))[0] for v,w in zip(nodes,weights))/np.sqrt(2*np.pi)
    single=conditional_hit(start,1.,0.,-.55,-.25)[0]
    assert abs(mixture-single)<1.e-10
    return dict(reference_finance=dict(original_vol=sig,index_vol=nu,index_drift=g,correlation=rho_fin,relative_vol=rel,reference_wall=pr.boundary),
                ordinary_physics=dict(correlation=-.55,noise_floor=.22,e_gain=.025,p_gain=.018,drift=-.25,initial_x=.35,initial_z=start),
                rows=rows,only_endpoints_hit=single,averaged_midpoint_hit=mixture,
                endpoint_only_worst_case_error_lower=abs(rows[0]['two_window_hit']-rows[1]['two_window_hit'])/2)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('pricing',type=Path);parser.add_argument('out',type=Path)
    args=parser.parse_args();args.out.write_text(json.dumps(main(args.pricing),indent=2,allow_nan=False)+'\n')