"""Use the two securities in He–Xiong: equity and the credit shortfall of a newly issued finite bond."""
import argparse
import json
from pathlib import Path
from dataclasses import replace
import numpy as np
from scipy.integrate import cumulative_simpson,quad
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.sparse import diags
from scipy.sparse.linalg import splu
from scipy.special import ndtr

from principal import load_engine


def first_derivative(q,discount):
    total=0.
    for b,a in q.terms(discount):
        k=a/q.width
        total-=b*ndtr(k)+np.exp(-.5*k*k)/(np.sqrt(2*np.pi)*q.width)
    return total

def compatibility(engine,policy=None):
    p=engine.Contract() if policy is None else policy
    q=engine.Prices(p);B=q.boundary
    bc=engine.Prices(replace(p,coupon=p.coupon+1)).boundary-B
    bd=engine.Prices(replace(p,principal=p.principal+1)).boundary-B
    f,g=first_derivative(q,0.),first_derivative(q,q.q)
    disc=np.exp(-q.q*p.maturity)
    matrix=[[bc,bd],[(disc*f-g)/q.q,-disc*f]]
    cp,dp=np.linalg.solve(matrix,[1.,p.recovery*(1-g)])
    slope=-q.A*f+(p.recovery*B/p.maturity-q.c/q.q)*g
    # Right-side one-sided, second-order log derivative; below B is immediate recovery.
    eps=1e-6
    fd=(-3*q.bond(0)+4*q.bond(eps)-q.bond(2*eps))/(2*eps)
    fair=q.c/q.q+q.A
    return dict(base_wall=B,default_free_same_liquidity_discount=fair,recovery_at_wall=p.recovery*B/p.maturity,
                bond_active_log_derivative=slope,bond_right_log_finite_difference=fd,bond_default_log_derivative=p.recovery*B/p.maturity,
                normalized_loss_left_derivative=-p.recovery/p.maturity,normalized_loss_right_derivative=-slope/B,
                joint_pasting_linear_system=matrix,unique_solution=dict(coupon_over_wall=cp,principal_over_wall=dp),
                matrix_determinant=np.linalg.det(matrix),wall_loss_in_units_of_B=q.credit_loss(0.)/B)

def make(engine,policy=None):
    q=engine.Prices(engine.Contract() if policy is None else policy);B=q.boundary
    x=np.linspace(0,3,769)
    y=np.log1p(x);E=np.array([q.equity(t)/B for t in y]);L=np.array([q.credit_loss(t)/B for t in y])
    def slope(f):
        eps=2e-5
        return [(f(xi+eps)-f(xi-eps))/(2*eps) for xi in x[1:]]
    lc=compatibility(engine,q.p)
    ep=[0.]+slope(lambda u:q.equity(np.log1p(u))/B)
    lp=[lc['normalized_loss_right_derivative']]+slope(lambda u:q.credit_loss(np.log1p(u))/B)
    assert np.min(E)>-1e-12 and np.min(L)>-1e-12 and np.max(np.diff(L))<1e-10
    return dict(knots=x.tolist(),equity=E.tolist(),equity_slope=ep,credit=L.tolist(),credit_slope=lp,
                wall=B,boundary=B,gamma=q.gamma,policy=vars(q.p),same_wall_multiplier=1/(q.gamma*L[0]),compatibility=lc)

class NativeReceiver:
    def __init__(self,table,style):
        if style not in ('native','native_normalized'):raise ValueError('unknown credit units')
        self.factor=table['same_wall_multiplier'] if style=='native_normalized' else 1.
        self.e=CubicHermiteSpline(table['knots'],table['equity'],table['equity_slope'],extrapolate=False)
        self.l=CubicHermiteSpline(table['knots'],table['credit'],table['credit_slope'],extrapolate=False)
        limit=float(table['knots'][-1]);x=np.linspace(0.,limit,int(round(8192*limit))+1)
        self.z=PchipInterpolator(x,cumulative_simpson(1/np.sqrt(self.fields(x)[0]),x=x,initial=0.),extrapolate=False)
    def fields(self,x):
        v=.22**2+4*(.025*self.e(x)+.018*self.factor*self.l(x))
        drift=-.25*np.sqrt(v)+.025*self.e(x,1)+.018*self.factor*self.l(x,1)
        return v,drift
    def tails(self,x):
        z=self.z(x);r=self.z(.2)
        def h(y,T):
            u=np.sqrt(T)
            return ndtr((-y+.25*T)/u)+np.exp(.5*y)*ndtr((-.25*T-y)/u)
        return np.stack([h(z,1.),h(z+r,.92)],axis=-1)

def backward(cell,n,steps):
    # Independent backward equation in the physical margin, with reset as delayed renewal boundary.
    x=np.linspace(0.,3.,n+1);dx=x[1];dt=1./steps
    v,b=cell.fields(x[1:-1])
    left=.5*v/dx**2-b/(2*dx);right=.5*v/dx**2+b/(2*dx)
    mat=diags([-dt*left[1:],1+dt*(left+right),-dt*right[:-1]],[-1,0,1],format='csc')
    solve=splu(mat).solve
    inside=np.zeros((n-1,2),order='F');reset=int(round(.2/dx))-1;lag=int(round(.08/dt))
    assert abs(x[reset+1]-.2)<1e-12 and abs(lag*dt-.08)<1e-12
    hist=[0.]
    for k in range(1,steps+1):
        inside[0,0]+=dt*left[0]
        if k>=lag:inside[0,1]+=dt*left[0]*hist[k-lag]
        inside=solve(inside);hist.append(inside[reset,0])
    probes=np.array([.10,.20,.35,.50,.70,1.])
    values=np.stack([np.interp(probes,x[1:-1],inside[:,k]) for k in (0,1)],1)
    direct=cell.tails(probes)
    return dict(grid=n,steps=steps,samples=probes.tolist(),backward=values.tolist(),closed=direct.tolist(),
                max_error_per_channel=abs(values-direct).max(0).tolist())

def validate(engine,table):
    q=engine.Prices(engine.Contract(**table['policy']));B=q.boundary
    results={}
    for style in ('native','native_normalized'):
        cell=NativeReceiver(table,style)
        direct=lambda x:quad(lambda u:1/np.sqrt(.22**2+.1*q.equity(np.log1p(u))/B+.072*cell.factor*q.credit_loss(np.log1p(u))/B),0,x,epsabs=1e-12)[0]
        grid=np.linspace(.04,.9,33)
        error=max(abs(cell.z(x)-direct(x)) for x in grid)
        pdes=[backward(cell,600,1000),backward(cell,1200,2000),backward(cell,2400,4000)]
        assert error<1.e-8 and max(pdes[-1]['max_error_per_channel'])<.00025
        results[style]=dict(factor=cell.factor,coordinate_max_error=error,at_margin_point35=cell.tails(.35).tolist(),physical_pde=pdes)
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for a in ['pricing','table','result']:p.add_argument(a,type=Path)
    p.add_argument('--simultaneous',action='store_true',help='Use the closest strictly feasible simultaneous-pasting contract in the registered grid.')
    args=p.parse_args();eg=load_engine(args.pricing);policy=eg.Contract()
    if args.simultaneous:
        from dual_search import solve_contract
        wall=eg.Prices(policy).boundary
        policy=replace(policy,premium=.08)
        ratios=solve_contract(eg,policy)
        if not ratios['feasible']:raise ValueError('inadmissible simultaneous-pasting contract')
        policy=replace(policy,coupon=wall*ratios['coupon'],principal=wall*ratios['principal'])
    t=make(eg,policy)
    args.table.write_text(json.dumps(t,separators=(',',':'))+'\n')
    args.result.write_text(json.dumps(validate(eg,t),indent=2)+'\n')