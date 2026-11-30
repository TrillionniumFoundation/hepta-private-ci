"""Independent event simulation, conservative population, wider matched ablations."""
import json
import numpy as np
from scipy.integrate import quad,solve_ivp
from scipy.optimize import brentq,least_squares
from forces import *


def recovery_controls():
    r=np.array([.12,.28,.47,.72]);v=1.25
    held_r=np.tile([.09,.19,.37,.54,.66,.83],3);held_u=np.repeat([1.15,1.27,1.4],6)
    y0=np.array([by_ode(x,v,TRUTH)[0] for x in r])
    test=np.array([by_ode(x,u,TRUTH)[0] for x,u in zip(held_r,held_u)])
    ef,pf=quotes(max(held_r))
    rows={}
    for k,bounds,start in [('dual',([0.,0.],[.58,2.]),[.3,.5]),
                     ('equity_offset',([0.,-1.149],[12.,3.]),[.5,-.5]),
                     ('put_offset',([0.,-1.149],[12.,3.]),[1.,-.3]),
                     ('linear',([-1.149,-1.149],[4.,4.]),[.1,-.1])]:
        train=Flight(r,v,k);held=Flight(held_r,held_u,k)
        if k in ('equity_offset','put_offset'):
            shift=ef if k=='equity_offset' else -pf
            for obj in (train,held):
                obj.basis[:,:,0]+=shift
                obj.endpoints[:,:,0]+=shift
        fit_rmse=[];param=[];edges=0
        for seed in range(81100,81200):
            y=y0+np.random.default_rng(seed).normal(0,.002,size=(32,4)).mean(0)
            res=least_squares(lambda t:train.values(t)[0]-y,start,jac=lambda t:train.values(t)[1],
                              bounds=bounds,gtol=1e-14,xtol=1e-14,ftol=1e-14)
            if not res.success:raise ArithmeticError(res.message)
            fit_rmse.append(float(np.sqrt(np.mean((held.values(res.x)[0]-test)**2))))
            param.append(res.x.tolist());edges+=int(any(res.active_mask))
        rows[k]=dict(held_rmse=fit_rmse,median=float(np.median(fit_rmse)),
                     params=param,bound_active=edges)
    return rows


def population():
    r=.47;tau=.12;u=1.25
    T=by_ode(r,u,TRUTH)[0];period=T+tau;J=1/period
    live=quad(lambda x:J/rate(x,u,TRUTH),0,r,epsabs=1e-12)[0]
    mean=[quad(lambda x:J*quotes(x)[i]/rate(x,u,TRUTH),0,r,epsabs=1e-12)[0] for i in range(2)]
    n=131072;phase=(np.arange(n)+.5)*period/n
    rows=[]
    for t in [.03,.25,2.4]:
        observed=float(np.floor((phase+t)/period).mean())
        hold=float(np.mean(np.mod(phase+t,period)<tau))
        rows.append(dict(horizon=t,mean_count=observed,exact_count=t*J,
                         refractory=hold,exact_refractory=tau*J))
    assert abs(live+tau*J-1)<2e-9
    assert all(abs(z['mean_count']-z['exact_count'])<=1/n and
               abs(z['refractory']-z['exact_refractory'])<=1/n for z in rows)
    return dict(reset=r,refractory=tau,T=T,stationary_flux=J,live_mass=live,
                refractory_mass=tau*J,mean_normalized_live_payoffs=mean,phase_grid=n,checks=rows)


def downstream():
    r=.76;u=1.04;slope=.55
    def event(t,y):return y[0]
    event.direction=-1;event.terminal=True
    def solve_raw(y,drive,duration):
        sol=solve_ivp(lambda t,s:[-rate(s[0],drive,TRUTH)],(0,duration),[y],events=event,
                      method='DOP853',rtol=2e-12,atol=3e-13)
        return sol.y[0,-1], float(sol.t_events[0][0]) if len(sol.t_events[0]) else None
    threshold=by_ode(r,u,TRUTH)[0]
    def response(t1):
        x,t=solve_raw(r,u,t1)
        if t is not None:return t
        return t1+solve_raw(x,u+slope,4)[1]
    delta=1e-5
    early=(response(threshold)-response(threshold-delta))/delta
    late=(response(threshold+delta)-response(threshold))/delta
    slope_left=1-rate(0,u,TRUTH)/rate(0,u+slope,TRUTH)
    one=two_cells(TRUTH);ode_result=response(one['t1'])
    return dict(collision_time=threshold,left_slope_predicted=slope_left,
                left_slope_ode=early,right_slope_predicted=0.,right_slope_ode=late,
                two_layer_ode_time=ode_result,quadrature_time=one['t2'])


if __name__=='__main__':
    out=dict(widened_controls=recovery_controls(),population=population(),downstream=downstream())
    print(json.dumps(out,indent=2))
