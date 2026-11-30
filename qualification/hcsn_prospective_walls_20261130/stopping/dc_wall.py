"""Bounded-quote, DC-sensitive physical pressure and recovery; no biological records are read."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq, root
from wall_oscillator import Cell


class DC:
    def __init__(self,path):
        self.c=Cell(path)
        self.a,self.eps,self.eta,self.g,self.u0,self.lam,self.d=1.4,.30,.25,.35,-.35,.50,.25
        self.h0,_,self.G0,_=self.quote(self.u0)
        self.ms=5/self.d

    def quote(self,u,native=False):
        z=4*np.tanh(u/4)
        s=1-z*z/16
        h=(np.expm1(self.c.gamma*z)/self.c.gamma if z<0 else -np.expm1(-z))
        hp=np.exp(self.c.gamma*z if z<0 else -z)*s
        if z<0:
            e=self.c.prices.equity(-z)/self.c.b if native else float(self.c.table(-z))
            ex=0. if native else float(self.c.dtable(-z))
        else:
            e=ex=0.
        return h,hp,self.eta*u-e,self.eta+ex*s

    def eq(self,pA,lam):
        j=pA/100.
        eq=brentq(lambda u:self.quote(u)[2]-self.G0-lam*j,-100.,100.,xtol=1e-14)
        h,hp,G,Gp=self.quote(eq)
        w=self.a*(h-self.h0)-(eq-self.u0)+self.g*j
        return np.array([eq,w]),self.a*hp-1,self.eps*Gp

    def field(self,y,pA,lam,native=False):
        h,hp,G,gp=self.quote(y[0],native)
        return np.array([self.a*(h-self.h0)-(y[0]-self.u0)-y[1]+self.g*pA/100,
                         self.eps*(G-self.G0-lam*pA/100)])

    def jac(self,u):
        _,hp,_,gp=self.quote(u)
        return np.array([[self.a*hp-1.,-1.],[self.eps*gp,0.]])

    def solve(self,pA,lam,initial,T,native=False,tolerant=False):
        def event(t,y):return y[0]
        event.direction=1
        method="Radau" if native else "DOP853"
        return solve_ivp(lambda t,y:self.field(y,pA,lam,native),(0,T),initial,method=method,
              rtol=(1e-7 if tolerant else 2e-10),atol=(1e-9 if tolerant else 2e-12),
              max_step=(.9 if tolerant else .35),events=event)

    def classify(self,pA,initial,T=450.,lam=None,tolerant=False):
        lam=self.lam if lam is None else lam
        y,trace,det=self.eq(pA,lam)
        sol=self.solve(pA,lam,initial,T,tolerant=tolerant)
        late=sol.t>T*.65
        crossing=sol.t_events[0]
        final=crossing[crossing>T*.65]
        return dict(pA=float(pA),equilibrium_u=float(y[0]),equilibrium_w=float(y[1]),
                    equilibrium_trace=float(trace),equilibrium_determinant=float(det),
                    first_wall_up_model_t=float(crossing[0]) if len(crossing) else None,
                    late_wall_up_count=len(final),last_three_periods=np.diff(crossing)[-3:].tolist(),
                    late_u_range=[float(np.min(sol.y[0,late])),float(np.max(sol.y[0,late]))],
                    final_offset_from_equilibrium=float(np.linalg.norm(sol.y[:,-1]-y))),sol

    def period(self,pA,guess):
        def integrate(theta,ret=False):
            w0,T=theta
            def fun(_,z):
                y=z[:2]
                A=self.jac(y[0])
                H=A@z[2:8].reshape(2,3)
                H[:,2]+=[self.g/100.,-self.eps*self.lam/100.]
                return np.r_[self.field(y,pA,self.lam),H.ravel(),A[0,0]]
            ini=np.r_[0.,w0,np.array([[1.,0.,0.],[0.,1.,0.]]).ravel(),0.]
            sol=solve_ivp(fun,(0,T),ini,method="DOP853",rtol=2e-10,atol=2e-12,max_step=.18)
            z=sol.y[:,-1]
            J=z[2:8].reshape(2,3)
            V=self.field(z[:2],pA,self.lam)
            B=np.column_stack((J[:,1]-[0.,1.],V))
            res=z[:2]-[0.,w0]
            if not ret:return res,B
            slope=np.linalg.solve(B,-J[:,2])
            return dict(pA=float(pA),period_model_t=float(T),period_ms=float(T*self.ms),up_w0=float(w0),
                crossing_velocity=float(self.field([0.,w0],pA,self.lam)[0]),
                transverse_floquet=float(np.exp(z[-1])),closure_error=float(abs(res).max()),
                period_derivative_ms_per_pA=float(slope[1]*self.ms),
                min_pressure=float(sol.y[0].min()),max_pressure=float(sol.y[0].max()))
        ans=root(integrate,guess,jac=True,tol=2e-10)
        if max(abs(ans.fun))>2e-7:raise ValueError("period shooting failed")
        return integrate(ans.x,True)

    def latency(self,I):
        def fun(_,q):
            y=q[:2]
            return np.r_[self.field(y,I,self.lam),
                         self.jac(y[0])@q[2:]+[self.g/100,-self.eps*self.lam/100]]
        def event(_,q):return q[0]
        event.direction=1
        event.terminal=True
        sol=solve_ivp(fun,(0.,100.),[self.u0,0.,0.,0.],method="DOP853",rtol=2e-10,atol=2e-12,
                      max_step=.20,events=event)
        if not len(sol.t_events[0]):return dict(pA=I,wall_crossing=False)
        z=sol.y_events[0][0]
        speed=self.field(z[:2],I,self.lam)[0]
        return dict(pA=I,wall_crossing=True,latency_ms=float(sol.t_events[0][0]*self.ms),
                    up_velocity=float(speed),latency_derivative_ms_per_pA=float(-self.ms*z[2]/speed))

    def trace_folds(self):
        def trace(u):return self.a*self.quote(u)[1]-1
        rows=[]
        for left,right in ((-4.,0.),(0.,4.)):
            u=brentq(trace,left,right)
            h,hp,G,gp=self.quote(u)
            z=4*np.tanh(u/4)
            s=1-z*z/16
            s2=-z*s/8
            s3=-(s*s+z*s2)/8
            alpha=self.c.gamma if z<0 else -1.
            hz=np.exp(alpha*z)
            f2=self.a*hz*(alpha*s*s+s2)
            f3=self.a*hz*(alpha*alpha*s**3+3*alpha*s*s2+s3)
            g2=(-float(self.c.table(-z,2))*s*s+float(self.c.dtable(-z))*s2) if z<0 else 0.
            rows.append(dict(u=float(u),pA=float(100*(G-self.G0)/self.lam),
                    derivative_trace_per_pA=float(f2*self.lam/(100*gp)),determinant=float(self.eps*gp),
                    normal_form_l1_in_uv_coordinates=float((f3-f2*g2/gp)/16)))
        return rows


def main(pricer):
    c=DC(pricer)
    folds=c.trace_folds()
    mid=-100*c.G0/c.lam
    sample_ps=(0.,65.,80.,82.,83.,85.,100.,mid,124.,126.,135.,145.,170.)
    rows=[]
    for I in sample_ps:
        r,_=c.classify(I,[c.u0,0.],T=450.,tolerant=True)
        rows.append(r)
    old=[]
    for I in (0.,80.,mid,145.):
        r,_=c.classify(I,[c.u0,0.],T=350.,lam=0.,tolerant=True)
        old.append(r)
    # Compare the response to each identical final current following different preparations.
    histories={}
    for I in (80.,82.,125.,126.,135.):
        eq,_,_=c.eq(I,c.lam)
        quiet,_=c.classify(I,eq+[1e-5,0.],T=650.,tolerant=True)
        _,source=c.classify(mid,[c.u0,0.],T=300.,tolerant=True)
        oscillatory,_=c.classify(I,source.y_events[0][-1],T=650.,tolerant=True)
        histories[str(I)]=dict(near_equilibrium=quiet,after_wall_cycle=oscillatory)
    cycle_data=[]
    for I in (80.,82.,100.,mid,115.,124.,126.):
        _,s=c.classify(I,[c.u0,0.],T=360.,tolerant=True)
        ev=s.t_events[0]
        if len(ev)>=3 and ev[-1]>300.:
            cy=c.period(I,[s.y_events[0][-1,1],ev[-1]-ev[-2]])
            if abs(I-mid)<1e-10:
                other=c.solve(I,c.lam,[0.,cy["up_w0"]],3.3*cy["period_model_t"],native=True)
                periods=np.diff(other.t_events[0])
                lo=c.period(I-.01,[cy["up_w0"],cy["period_model_t"]])
                hi=c.period(I+.01,[cy["up_w0"],cy["period_model_t"]])
                cy.update(max_direct_pricer_Radau_period_diff=float(max(abs(periods-cy["period_model_t"]))),
                          centered_period_derivative_ms_per_pA=(hi["period_ms"]-lo["period_ms"])/.02)
            cycle_data.append(cy)
    lats=[c.latency(I) for I in (80.,82.,83.,100.,109.,mid,110.,124.,126.)]
    base=c.latency(mid)
    derivative=(c.latency(mid+.01)["latency_ms"]-c.latency(mid-.01)["latency_ms"])/.02
    return dict(pricer_sha256="fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35",
        parameters=dict(a=c.a,eta=c.eta,epsilon=c.eps,fast_gain_per_100pA=c.g,
                        slow_gain_per_100pA=c.lam,u0=c.u0,model_time_per_5ms=c.d),
        wall_equilibrium_pA=mid,trace_zero=folds,step_from_fixed_rest=rows,original_fast_only=old,
        history_comparisons=histories,periodic_wall_crossings=cycle_data,first_up_latency=lats,
        centered_check_at_wall_current=dict(sensitivity=base["latency_derivative_ms_per_pA"],finite_difference=derivative))


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("upstream_pricer",type=Path)
    opt=arg.parse_args()
    print(json.dumps(main(opt.upstream_pricer),indent=2,allow_nan=False))
