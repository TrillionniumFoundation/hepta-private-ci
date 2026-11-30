"""Locate folds of the periodic return map and a physical-wall grazing event."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import root
from dc_wall import DC


def return_map(cell):
    def one(v,I,detail=False,native=False):
        if v<=0:raise ValueError("nonpositive section speed")
        eq,_,_=cell.eq(I,cell.lam)
        uc=eq[0]
        def rhs(_,z):
            u,w,t=z
            _,dh,G,_=cell.quote(u,native)
            fp=cell.a*dh-1
            return [w,fp*w-cell.eps*(G-cell.G0-cell.lam*I/100.),fp]
        def peak(t,z):return z[1]
        peak.direction=-1
        peak.terminal=False
        def valley(t,z):return z[1]
        valley.direction=1
        valley.terminal=False
        def cross(t,z):return z[0]-uc
        cross.direction=1
        cross.terminal=True
        first=solve_ivp(rhs,(0,1e-5),[uc,v,0.],rtol=1e-11,atol=1e-13)
        sol=solve_ivp(rhs,(1e-5,90),first.y[:,-1],events=(cross,peak,valley),method=("Radau" if native else "DOP853"),
                      rtol=2e-10,atol=2e-12,max_step=.23)
        if not len(sol.t_events[0]):raise ValueError("no Poincare return")
        end=sol.y_events[0][0]
        if detail:
            return dict(section_v=float(v),pA=float(I),section_u=float(uc),
                       u_max=float(sol.y_events[1][0,0]),u_min=float(sol.y_events[2][0,0]),
                       T_model=float(sol.t_events[0][0]),T_ms=float(sol.t_events[0][0]*cell.ms),
                       return_residual=float(end[1]-v),exp_divergence=float(np.exp(end[2])),
                       one_return_speed_derivative=float(v/end[1]*np.exp(end[2])))
        return end[1]-v,end[2],sol.y_events[2][0,0]
    return one


def main(path):
    cell=DC(path)
    one=return_map(cell)
    folds=[]
    for guess in ((.133,73.),(.162,126.52)):
        def fun(x):
            h,div,_=one(np.exp(x[0]),x[1])
            return [h,div]
        solved=root(fun,[np.log(guess[0]),guess[1]],tol=1e-8)
        v,I=np.exp(solved.x[0]),solved.x[1]
        row=one(v,I,True)
        if abs(row["return_residual"])>1e-7 or abs(row["exp_divergence"]-1)>1e-6 or v<.001:
            raise ArithmeticError(f"not a fold: {row}")
        estimates=[]
        for dv,dI in ((.0004,.002),(.0002,.001)):
            h0=one(v,I)[0]
            curvature=(one(v+dv,I)[0]+one(v-dv,I)[0]-2*h0)/dv**2
            current=(one(v,I+dI)[0]-one(v,I-dI)[0])/(2*dI)
            estimates.append(dict(velocity_increment=dv,current_increment_pA=dI,Hvv=curvature,HI=current))
        row["nondegeneracy"]=estimates
        replay=one(v,I,True,True)
        row["independent_native_Radau"]=dict(T_ms=replay["T_ms"],return_residual=replay["return_residual"],
                                              multiplier=replay["exp_divergence"])
        folds.append(row)
    def graze(x):
        h,_,minimum=one(np.exp(x[0]),x[1])
        return [h,minimum]
    sol=root(graze,[np.log(.162),126.5],tol=1e-8)
    mark=one(np.exp(sol.x[0]),sol.x[1],True)
    if abs(mark["u_min"])>1e-6 or abs(mark["return_residual"])>1e-7:
        raise ArithmeticError("no physical grazing")
    return dict(cycle_folds=folds,physical_wall_grazing_on_unstable_cycle=mark)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pricer",type=Path)
    print(json.dumps(main(parser.parse_args().pricer),indent=2,allow_nan=False))
