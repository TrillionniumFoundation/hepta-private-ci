"""Exact-price derivatives, fold asymptotics, and finite-window gradients in the sealed slow ODE."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import tempfile
import zipfile

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from scipy.special import expit


PINS={"bifurcation/regime.py":"b1563ff92e31099dc4a898ba656034356d83257174acb64b41773817b3f8a506",
      "fft/hepta_spiking/pricing.py":"fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35"}
GAIN=4.0
TAU=6.0


def source(path, temp):
    with zipfile.ZipFile(path) as z:
        for name,expected in PINS.items():
            data=z.read(name)
            if hashlib.sha256(data).hexdigest()!=expected:
                raise ValueError("source pin changed: "+name)
            target=temp/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    spec=importlib.util.spec_from_file_location("phase_original",temp/"bifurcation/regime.py")
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module.Cell()


def tanh_money(value,first,second):
    u=math.tanh(value/20.0); u1=(1-u*u)/20.0
    return u,u1*first,u1*(second-u*first**2/10.0)


def derivatives(cell,z):
    tan=math.tanh(cell.k*(z-.5));scale=1+cell.a*tan
    s1=cell.a*cell.k*(1-tan*tan);s2=-2*cell.k*tan*s1
    l1=s1/scale;l2=s2/scale-l1*l1
    h=.4-math.log(scale);h1=-l1;h2=-l2
    law=cell.law;gam,eta=law.gamma,law.eta
    first=math.exp(-gam*h)*law.cash_integral(-gam,0.,h)
    last=math.exp(eta*h)*law.cash_integral(eta,h,math.inf)
    equity=(first+last)/law.speed
    equity_x=(-gam*first+eta*last)/law.speed
    net=law.p.payout*law.boundary*math.exp(h)+law.bond(h)-(1-law.p.tax)*law.p.coupon-law.par
    equity_xx=(gam**2*first+eta**2*last-(gam+eta)*net)/law.speed
    e=scale*equity;e1=s1*(equity-equity_x);e2=s2*(equity-equity_x)-s1*l1*(equity_x-equity_xx)
    p=cell.b*scale/gam*math.exp(-gam*h);p1=p*(1+gam)*l1;p2=p*((1+gam)*l2+(1+gam)**2*l1*l1)
    p_vec=tanh_money(p,p1,p2);e_vec=tanh_money(e,e1,e2)
    force,f1,f2=(a-b for a,b in zip(p_vec,e_vec))
    t=z*h/(1-z);t1=h/(1-z)**2+z*h1/(1-z);t2=2*h/(1-z)**3+2*h1/(1-z)**2+z*h2/(1-z)
    denom=-math.expm1(-t)
    current=t+math.log(denom)-GAIN*force
    current_first=t1/denom-GAIN*f1
    current_second=t2/denom-math.exp(-t)*t1*t1/denom**2-GAIN*f2
    return current,current_first,current_second,h,h1,force,f1


def slope(cell,z,I):
    _,_,_,h,h1,force,force_prime=derivatives(cell,z)
    arg=I+GAIN*force;d=np.logaddexp(0,arg);di=expit(arg)
    fi=h*di/(h+d)**2
    fz=(h*di*GAIN*force_prime-d*h1)/(h+d)**2
    return float(fi),float(fz-1)


def rhs(cell,z,current):
    # Perturbed initial-value tests call the original undiscretized equity/put price function.
    h=cell.margin(z);d=np.logaddexp(0,current+GAIN*cell.exact_force(z))
    return float((d/(h+d)-z)/TAU)


def window(cell,z,current,t):
    fi,a=slope(cell,z,current)
    analytic=fi*t/TAU if abs(a*t/TAU)<1e-14 else fi*math.expm1(a*t/TAU)/a
    def evolved(i):
        sol=solve_ivp(lambda time,state:[rhs(cell,float(state[0]),i)],(0,t),[z],method='DOP853',
                      rtol=2e-13,atol=3e-15,max_step=min(t/5,1.5))
        if not sol.success: raise RuntimeError(sol.message)
        return float(sol.y[0,-1])
    # Same initial z for +epsilon and -epsilon, including when z is exactly on a fold.
    estimates=[]
    for eps in (4e-6,2e-6,1e-6):
        estimates.append((evolved(current+eps)-evolved(current-eps))/(2*eps))
    ext=(4*estimates[-1]-estimates[-2])/3
    return {"T":t,"analytic":analytic,"centered":estimates,"epsilons":[4e-6,2e-6,1e-6],
            "richardson":ext,"last_centered_error":abs(estimates[-1]-analytic),
            "richardson_error":abs(ext-analytic)}


def run(cell):
    interpolated=cell.folds(GAIN)
    folds=[brentq(lambda z:derivatives(cell,z)[1],center-.015,center+.015,xtol=2e-15) for center,_ in interpolated]
    currents=[derivatives(cell,z)[0] for z in folds];mid=float(np.mean(currents))
    intervals=[1e-5,*folds,.99999]
    roots=[brentq(lambda z:derivatives(cell,z)[0]-mid,a,b,xtol=2e-15) for a,b in zip(intervals,intervals[1:])]
    points=[]
    for name,z,I,window_times in zip(("low_stable","middle_unstable","high_stable","upper_drive_fold","lower_drive_fold"),
            roots+folds,[mid]*3+currents,[(1.,6.,24.,60.),(1.,6.,12.,24.),(1.,6.,24.,60.),(1.,6.,24.,60.),(1.,6.,24.,60.)]):
        cur,ip,ipp,*_=derivatives(cell,z);fi,a=slope(cell,z,I)
        e=.0001
        p=lambda v:cell.exact_force(v)
        direct_fp=(p(z-2*e)-8*p(z-e)+8*p(z+e)-p(z+2*e))/(12*e)
        direct_fpp=(-p(z+2*e)+16*p(z+e)-30*p(z)+16*p(z-e)-p(z-2*e))/(12*e*e)
        # Numerically differentiate the independently evaluated equilibrium-current function.
        def i_standalone(v):
            t=v*cell.margin(v)/(1-v)
            return t+np.log(-np.expm1(-t))-GAIN*cell.exact_force(v)
        curvature=(-i_standalone(z+2*e)+16*i_standalone(z+e)-30*i_standalone(z)+16*i_standalone(z-e)-i_standalone(z-2*e))/(12*e*e)
        points.append({"name":name,"z":z,"I":I,"F_I":fi,"F_z_minus_one":a,"current_first":ip,
                       "current_second":ipp,"direct_current_second":curvature,"quote_first_fd_error":abs(direct_fp-derivatives(cell,z)[6]),
                       "quote_second_fd":direct_fpp,"equilibrium_rhs":rhs(cell,z,I),"implicit_identity_error":abs(a+fi*ip),
                       "windows":[window(cell,z,I,t) for t in window_times]})
    approach=[]
    for z0 in folds:
        i0,_,curv,*_=derivatives(cell,z0)
        sign=math.copysign(1,curv)
        for gap in (1e-3,1e-4,1e-5,1e-6,1e-7,1e-8):
            iv=i0+sign*gap
            for direction in (-1,1):
                za,zb=sorted((z0,z0+direction*.025))
                zz=brentq(lambda z:derivatives(cell,z)[0]-iv,za,zb,xtol=3e-15)
                _,ip,*_=derivatives(cell,zz)
                fi,a=slope(cell,zz,iv)
                shift=math.sqrt(2*gap/abs(curv))
                sensitivity=1/ip
                approach.append({"fold_z":z0,"abs_current_gap":gap,"side":direction,"z":zz,
                   "abs_observed_shift_over_leading":abs(zz-z0)/shift,
                   "abs_equilibrium_derivative":abs(sensitivity),
                   "abs_sensitivity_over_leading":abs(sensitivity)*math.sqrt(2*abs(curv)*gap),
                   "relaxation_or_growth_time":TAU/abs(a),
                   "finite_T6_sensitivity":fi*math.expm1(a)/a})
    errors={key:max(w[key] for row in points for w in row["windows"]) for key in ("last_centered_error","richardson_error")}
    assert errors["last_centered_error"]<1e-5 and errors["richardson_error"]<1e-6
    assert max(abs(row["equilibrium_rhs"]) for row in points)<1e-12
    assert max(row["implicit_identity_error"] for row in points)<1e-12
    assert max(abs(row["current_second"]-row["direct_current_second"]) for row in points)<3e-5
    for row in approach:
        if row["abs_current_gap"]==1e-8:
            assert abs(row["abs_observed_shift_over_leading"]-1)<1e-4
            assert abs(row["abs_sensitivity_over_leading"]-1)<1e-4
    return {"source_hashes":PINS,"gain":GAIN,"tau":TAU,"archived_interpolation_folds":interpolated,
            "mid_current_exact":mid,"points":points,"window_errors":errors,"fold_approach":approach}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("source_zip",type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result=run(source(args.source_zip,Path(tmp)))
    print(json.dumps(result,indent=2,allow_nan=False))
