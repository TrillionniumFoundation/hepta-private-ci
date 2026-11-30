"""Two-dimensional common-wall relaxation cell, transverse crossings and period sensitivity."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline
from scipy.optimize import root


PRICE_SHA = "fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35"


class Cell:
    def __init__(self,pricer):
        if hashlib.sha256(pricer.read_bytes()).hexdigest()!=PRICE_SHA:
            raise ValueError("source pricing mismatch")
        spec=importlib.util.spec_from_file_location("original_hcsn_prices",pricer)
        mod=importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=mod
        spec.loader.exec_module(mod)
        self.prices=mod.Prices(mod.Contract())
        self.gamma=self.prices.gamma
        self.b=self.prices.boundary
        self.eta,self.eps,self.k=.25,.30,1.
        x=np.linspace(0.,4.,4097)
        eq=self.prices.equity
        val=np.array([eq(float(v))/self.b for v in x])
        slope=(eq(4.00001)-eq(3.99999))/(2e-5*self.b)
        self.table=CubicSpline(x,val,bc_type=((1,0.),(1,slope)),extrapolate=False)
        self.dtable=self.table.derivative()
        mids=(x[:-1]+x[1:])/2
        self.table_error=float(max(abs(self.table(mids)-np.array([eq(float(v))/self.b for v in mids]))))

    def field(self,u,kind,native=False):
        if kind=="generic":
            y=np.tanh(u)
            panic,dp=y,1-y*y
        elif u<0:
            ep=np.exp(self.gamma*u)
            panic,dp=np.expm1(self.gamma*u)/self.gamma,ep
        else:
            ep=np.exp(-u)
            panic,dp=-np.expm1(-u),ep
        if kind=="no_equity" or u>=0:
            e,de=0.,0.
        elif native:
            e=self.prices.equity(-u)/self.b
            de=0. # The second independent integrator requests only the physical vector field.
        elif -u<=4:
            e,de=float(self.table(-u)),float(self.dtable(-u))
        else:
            raise ValueError("outside validated equity lookup, enlarge and recertify")
        return panic,dp,self.eta*u-e,self.eta+de

    def evolve(self,a,kind,initial,duration,native=False):
        def f(_,z):
            p,_,g,_=self.field(z[0],kind,native)
            return [a*p-self.k*z[0]-z[1],self.eps*g]
        def section(_,z):
            return z[0]
        section.direction=1
        method="Radau" if native else "DOP853"
        sol=solve_ivp(f,(0,duration),initial,method=method,rtol=2e-9,atol=2e-11,
                      max_step=.32,events=section)
        if not sol.success:
            raise ArithmeticError(sol.message)
        return sol

    def crossing(self,a,kind,guess):
        def end(y,full=False):
            w0,period=y
            def f(_,z):
                u,w=z[:2]
                p,dp,g,dg=self.field(u,kind)
                jac=np.array([[a*dp-self.k,-1.],[self.eps*dg,0.]])
                tangent=jac@z[2:8].reshape(2,3)
                tangent[:,2]+=[p,0.]
                return np.r_[a*p-self.k*u-w,self.eps*g,tangent.ravel(),a*dp-self.k]
            start=np.r_[0.,w0,np.array([[1.,0.,0.],[0.,1.,0.]]).ravel(),0.]
            z=solve_ivp(f,(0,period),start,method="DOP853",rtol=1e-10,atol=1e-12,
                        max_step=.14)
            finish=z.y[:,-1]
            u,w=finish[:2]
            p,_,g,_=self.field(u,kind)
            j=finish[2:8].reshape(2,3)
            velocity=np.array([a*p-self.k*u-w,self.eps*g])
            boundary_j=np.column_stack((j[:,1]-[0.,1.],velocity))
            residual=finish[:2]-[0.,w0]
            if not full:
                return residual,boundary_j
            deriv=np.linalg.solve(boundary_j,-j[:,2])
            return dict(initial_recovery=float(w0),period=float(period),wall_speed=float(-w0),
                        min_stress=float(z.y[0].min()),max_stress=float(z.y[0].max()),
                        max_closure_error=float(abs(residual).max()),
                        transverse_floquet=float(np.exp(finish[-1])),
                        period_derivative_wrt_gain=float(deriv[1]),
                        recovery_derivative_wrt_gain=float(deriv[0]),
                        frequency_wrt_gain=float(-deriv[1]/period**2))
        solved=root(end,guess,jac=True,tol=1e-9)
        if not solved.success and max(abs(solved.fun))>5e-7:
            raise ArithmeticError(solved.message)
        return end(solved.x,True)


def main(path):
    cell=Cell(path)
    rows=[]
    for a,kind in ((0.7,"dual"),(1.,"dual"),(1.15,"dual"),(1.4,"dual"),
                   (1.8,"dual"),(1.4,"no_equity"),(1.4,"generic"),(0.,"dual")):
        sol=cell.evolve(a,kind,[.12,-.04],600)
        times=sol.t_events[0]
        report=dict(gain=a,kind=kind,end_norm=float(np.linalg.norm(sol.y[:,-1])),
                    final_100_peak_norm=float(np.linalg.norm(sol.y[:,sol.t>=500],axis=0).max()))
        if a>1:
            t=times[times>=300]
            if len(t)<3:
                raise ArithmeticError("insufficient late crossings")
            guess=[sol.y_events[0][-1,1],t[-1]-t[-2]]
            cycle=cell.crossing(a,kind,guess)
            if not (cycle["min_stress"]<0<cycle["max_stress"] and cycle["wall_speed"]>0
                    and cycle["max_closure_error"]<1e-6):
                raise ArithmeticError("non-transverse or unclosed orbit")
            report.update(cycle)
            report["late_periods"]=np.diff(t)[-3:].tolist()
            if (a,kind)==(1.4,"dual"):
                low=cell.crossing(a-.001,kind,guess)
                high=cell.crossing(a+.001,kind,guess)
                fd=(high["period"]-low["period"])/.002
                native=cell.evolve(a,kind,[0.,cycle["initial_recovery"]],3.5*cycle["period"],native=True)
                native_periods=np.diff(native.t_events[0])
                report.update(independent_Radau_direct_price_periods=native_periods.tolist(),
                              maximum_native_period_difference=float(max(abs(native_periods-cycle["period"]))),
                              centered_period_derivative=fd,derivative_discrepancy=abs(fd-cycle["period_derivative_wrt_gain"]))
        rows.append(report)
    return dict(contract_wall=cell.b,put_exponent=cell.gamma,leak=cell.k,
                linear_recovery=cell.eta,slow_rate=cell.eps,source_sha256=PRICE_SHA,
                max_table_error_at_4096_midpoints=cell.table_error,results=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("upstream_pricer",type=Path)
    args=parser.parse_args()
    print(json.dumps(main(args.upstream_pricer),indent=2,allow_nan=False))
