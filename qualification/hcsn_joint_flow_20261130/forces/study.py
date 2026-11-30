import json
import sys
import hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares,brentq
from forces import *

KINDS=['dual','equity_offset','put_offset','linear']
BOUNDS={'dual':([0.,0.],[.58,2.]),'equity_offset':([0.,-.18],[.58,1.]),
        'put_offset':([0.,-.9],[2.5,1.]),'linear':([-.95,-.95],[1.5,1.5])}
START={'dual':[.2,.45],'equity_offset':[.2,.1],'put_offset':[.6,0.],'linear':[0.,0.]}


def recover():
    designs={'repeated':[.35]*4,'near':[.015,.025,.035,.045],'mixed':[.12,.28,.47,.72]}
    held_r=np.array([.09,.19,.37,.54,.66,.83]*3)
    held_u=np.repeat([1.15,1.27,1.4],6)
    held={k:Flight(held_r,held_u,k) for k in KINDS}
    held_truth=held['dual'].values(TRUTH)[0]
    out={}
    for design,r in designs.items():
        models={k:Flight(r,1.25,k) for k in KINDS}
        truth,j=models['dual'].values(TRUTH);ss=np.linalg.svd(j,compute_uv=False)
        stats={}
        for kind,model in models.items():
            estimates=[];held_err=[];active=0
            for seed in range(81100,81200):
                y=truth+np.random.default_rng(seed).normal(0,.002,size=(32,len(r))).mean(axis=0)
                f=least_squares(lambda v:(model.values(v)[0]-y),START[kind],
                                jac=lambda v:model.values(v)[1],bounds=BOUNDS[kind],
                                gtol=1e-14,xtol=1e-14,ftol=1e-14)
                if not f.success:raise ArithmeticError(f.message)
                estimates.append(f.x.tolist());active+=int(bool(np.any(f.active_mask!=0)))
                residual=held[kind].values(f.x)[0]-held_truth
                held_err.append(float(np.sqrt(np.mean(residual**2))))
            A=np.array(estimates)
            stats[kind]=dict(estimates=estimates,noise_draws=100,active_bounds=active,
                held_rmse=held_err,median_held_rmse=float(np.median(held_err)),
                rmse_by_gain=np.sqrt(np.mean((A-TRUTH)**2,axis=0)).tolist() if kind=='dual' else None)
        out[design]=dict(r=r,truth=truth.tolist(),J=j.tolist(),singular_values=ss.tolist(),
             rank=int(np.linalg.matrix_rank(j)),condition=float(ss[0]/ss[1]) if ss[1]>1e-14 else None,
             stats=stats)
    return out


def check():
    r=np.array([.015,.12,.28,.47,.72]);u=np.array([1.4,1.25,1.25,1.25,1.18])
    flight=Flight(r,u);q,j=flight.values(TRUTH)
    rows=[]
    for i,(x,drive) in enumerate(zip(r,u)):
        actual,grad=by_ode(x,drive,TRUTH)
        fd=[];h=1e-5
        for direction in np.eye(2):
            a=by_ode(x,drive,TRUTH+h*direction)[0]
            b=by_ode(x,drive,TRUTH-h*direction)[0]
            fd.append((a-b)/(2*h))
        rows.append(dict(r=x,u=drive,time=q[i],ode_time=actual,analytic=j[i].tolist(),
            ode_variational=grad.tolist(),ode_difference=fd))
    rs=np.array([.005,.01,.02,.04]);_,J=Flight(rs,1.25).values(TRUTH)
    asym=dict(r=rs.tolist(),call_norm=(J[:,0]/rs**3).tolist(),put_norm=(-J[:,1]/rs).tolist())
    T=Flight([.35],1.25).values(TRUTH)[0][0]
    aliases=[]
    for a in [.2,.3,.4,.5,.56]:
        cell=Flight([.35],1.25)
        b=brentq(lambda value:cell.values([a,value])[0][0]-T,0.,2.)
        aliases.append(dict(a=a,b=b,shared_r35=T,
            other_r72=Flight([.72],1.25).values([a,b])[0][0]))
    # Exact contact curvature follows directly from the equity ODE at x=0.
    c=Contract();net=c.payout*P.boundary-(1-c.tax)*c.coupon + c.recovery*P.boundary/c.maturity - P.par
    e2=-2*net/(P.boundary*c.sigma**2)
    d0=1.25+TRUTH[1]/P.gamma
    asym['limit_call']=e2/(6*d0*d0);asym['limit_put']=1/(P.gamma*d0*d0)
    base=two_cells(TRUTH);fd=[]
    for d in np.eye(2):
        fd.append((two_cells(TRUTH+1e-5*d)['t2']-two_cells(TRUTH-1e-5*d)['t2'])/(2e-5))
    base['finite_difference']=fd
    # Initial drift speed vanishes at the stall point. Evaluate the singularity from below.
    xstar=brentq(lambda x:rate(x,1.25,TRUTH),.8,1.8)
    from scipy.integrate import quad
    near=[]
    for delta in [.01,.001,.0001,.00001]:
        t=quad(lambda y:1/rate(y,1.25,TRUTH),0,xstar-delta,epsabs=1e-9)[0]
        near.append([delta,t])
    return dict(event_checks=rows,small_r=asym,aliases=aliases,chain=base,
            stall=dict(critical_margin=xstar,approach=near,upper_speed=rate(xstar+.01,1.25,TRUTH)))


if __name__=='__main__':
    checks=check();studies=recover()
    assert max(abs(t['ode_time']-t['time']) for t in checks['event_checks'])<2e-9
    assert max(np.max(abs(np.array(t['ode_variational'])-t['analytic'])) for t in checks['event_checks'])<3e-8
    assert max(abs(np.array(checks['chain']['finite_difference'])-checks['chain']['upstream_jacobian']))<2e-8
    assert studies['repeated']['rank']==1 and studies['mixed']['rank']==2
    print(json.dumps(dict(contract=vars(Contract()),boundary=P.boundary,gamma=P.gamma,truth=TRUTH.tolist(),
                     checks=checks,studies=studies),indent=2))
