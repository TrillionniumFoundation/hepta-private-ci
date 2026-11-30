"""Nonhomothetic He–Xiong receivers. Fixed coupon makes an emitted wall identify principal and price geometry."""
import argparse
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.special import ndtr


def load_engine(source):
    spec=importlib.util.spec_from_file_location("principal_quote_engine",source)
    engine=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=engine
    spec.loader.exec_module(engine)
    return engine


def make_table(engine):
    policy=engine.Contract()
    price=engine.Prices(policy)
    wall=price.boundary
    # Both coefficients are partial derivatives of the exact equation for B.
    bc=engine.Prices(replace(policy,coupon=policy.coupon+1)).boundary-wall
    bd=engine.Prices(replace(policy,principal=policy.principal+1)).boundary-wall
    knots=np.linspace(0.,2.,257)
    rows=[]
    for B in wall*np.exp([-.22,.22]):
        D=(B-bc*policy.coupon)/bd
        p=replace(policy,principal=D)
        q=engine.Prices(p)
        assert abs(q.boundary-B)<3e-12
        price_at=lambda x:q.equity(np.log1p(x))/B
        dx=2e-5
        derivatives=[0.]+[(price_at(x+dx)-price_at(x-dx))/(2*dx) for x in knots[1:]]
        slack=[D-policy.recovery*B,policy.coupon-(p.r+p.premium)*policy.recovery*B,
               -(p.payout*B-(1-p.tax)*p.coupon+(policy.recovery*B-D)/p.maturity)]
        assert min(slack)>0
        rows.append(dict(boundary=B,coupon_over_wall=p.coupon/B,principal=D,
                         equity=[price_at(x) for x in knots],slope=derivatives,stopping_slacks=slack))
    return dict(policy=vars(policy),wall=wall,coefficient_coupon=bc,coefficient_principal=bd,
                gamma=price.gamma,knots=knots.tolist(),rows=rows)


class PrincipalReceiver:
    def __init__(self,table,order=40):
        self.table=table
        self.a,self.b=table['rows']
        self.ea,self.eb=[CubicHermiteSpline(table['knots'],row['equity'],row['slope'],extrapolate=False) for row in (self.a,self.b)]
        self.wa,self.wb=[r['coupon_over_wall'] for r in (self.a,self.b)]
        self.nodes,self.weights=[v/2 for v in np.polynomial.legendre.leggauss(order)]
        self.nodes+=.5
        self.wall=table['wall'];self.coupon=table['policy']['coupon'];self.gamma=table['gamma']

    def principal(self,B):
        return (np.asarray(B)-self.table['coefficient_coupon']*self.coupon)/self.table['coefficient_principal']

    def validate_wall(self,B):
        if np.any(~np.isfinite(B)) or np.any((B<self.a['boundary']-1e-10)|(B>self.b['boundary']+1e-10)):
            raise ValueError('wall outside certified stopping range')

    def quotes(self,x,B,validate=True):
        x,B=np.broadcast_arrays(x,B)
        if np.any(~np.isfinite(x)) or np.any((x<0)|(x>self.table['knots'][-1])):
            raise ValueError('margin outside price interpolation range')
        if validate:self.validate_wall(B)
        ea,eb=self.ea(x),self.eb(x)
        ew=(eb-ea)/(self.wb-self.wa)
        return ea+ew*(self.coupon/B-self.wa),(1+x)**(-self.gamma)/self.gamma,ew

    def z(self,x,B,noise=.22,ke=.025,kp=.018,validate=True):
        x,B=np.broadcast_arrays(x,B)
        xi=x[...,None]*self.nodes
        e,p,ew=self.quotes(xi,B[...,None],validate)
        variance=noise**2+4*(ke*e+kp*p)
        z=x*((1/np.sqrt(variance))@self.weights)
        zw=-2*ke*x*((ew/variance**1.5)@self.weights)
        return z,zw

    def tails(self,asset,B,validate=True):
        B=np.asarray(B);x=asset/B-1
        if np.any(x<0):raise ValueError('active receiver requires asset at or above B')
        z,zw=self.z(x,B,validate=validate)
        zd,zdw=self.z(.20,B,validate=validate)
        e,p,_=self.quotes(x,B,validate)
        zx=1/np.sqrt(.22**2+4*(.025*e+.018*p))
        tails=[];full=[];fixed=[]
        for n,T in [(1,1.),(2,.92)]:
            y=z+(n-1)*zd
            mu=-.25;s=np.sqrt(T);a=(-y-mu*T)/s;b=(mu*T-y)/s
            reflection=np.exp(-2*mu*y)
            h=ndtr(a)+reflection*ndtr(b)
            pdf=lambda t:np.exp(-.5*t*t)/np.sqrt(2*np.pi)
            dh=-(pdf(a)+reflection*pdf(b))/s-2*mu*reflection*ndtr(b)
            spatial=-asset/B**2*zx
            geometry=-self.coupon/B**2*(zw+(n-1)*zdw)
            tails.append(h);full.append(dh*(spatial+geometry));fixed.append(dh*spatial)
        return tuple(np.stack(a,axis=-1) for a in (tails,full,fixed))


def verify(pricer,cells):
    table=cells.table;policy=pricer.Contract();B0=cells.wall
    from scipy.integrate import quad
    rng=np.random.default_rng(81306)
    errors=[];grad=[];freeze=[];wall_error=[];tail_error=[]
    for B in B0*np.exp(rng.uniform(-.219,.219,49)):
        q=pricer.Prices(replace(policy,principal=float(cells.principal(B))))
        wall_error.append(abs(B-q.boundary))
        for x in rng.uniform(0,1.5,6):errors.append(abs(cells.quotes(x,B)[0]-q.equity(np.log1p(x))/B))
        V=1.38*B0;x=V/B-1
        direct=lambda m:quad(lambda u:1/np.sqrt(.22**2+.1*q.equity(np.log1p(u))/q.boundary+.072*(1+u)**-q.gamma/q.gamma),0,m,epsabs=1e-12)[0]
        z,d=direct(x),direct(.20)
        hits=lambda f,T:ndtr((-f+.25*T)/np.sqrt(T))+np.exp(.5*f)*ndtr((-.25*T-f)/np.sqrt(T))
        exact=np.array([hits(z,1.),hits(z+d,.92)])
        h,g,fr=cells.tails(V,B)
        eps=1.e-4
        fd=(cells.tails(V,B+eps)[0]-cells.tails(V,B-eps)[0])/(2*eps)
        grad.append(abs(fd-g));freeze.append(abs(fr-g)/abs(g));tail_error.append(abs(h-exact))
    collisions=[]
    for coupon in [5.5,7.5]:
        D=(B0-table['coefficient_coupon']*coupon)/table['coefficient_principal']
        q=pricer.Prices(replace(policy,coupon=coupon,principal=D))
        assert abs(q.boundary-B0)<5e-12
        z=quad(lambda u:1/np.sqrt(.22**2+.1*q.equity(np.log1p(u))/q.boundary+.072*(1+u)**-q.gamma/q.gamma),0,.35)[0]
        collisions.append(dict(coupon=coupon,principal=D,actual_wall=q.boundary,equity=q.equity(np.log1p(.35)),
                               hit=ndtr(-z+.25)+np.exp(.5*z)*ndtr(-.25-z)))
    ans=dict(max_wall_error=max(wall_error),max_normalized_equity_error=max(errors),
             max_hit_error=np.max(tail_error,axis=0).tolist(),max_total_gradient_fd_error=np.max(grad,axis=0).tolist(),
             freeze_geometry_relative_error_range=[np.min(freeze,axis=0).tolist(),np.max(freeze,axis=0).tolist()],
             collision=collisions,stopping_slacks=[row['stopping_slacks'] for row in table['rows']])
    assert max(errors)<1e-7 and np.max(tail_error)<1e-7 and np.max(grad)<1e-8
    return ans


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ['pricer','table','result']:p.add_argument(arg,type=Path)
    args=p.parse_args();engine=load_engine(args.pricer);table=make_table(engine)
    args.table.write_text(json.dumps(table,separators=(',',':'))+'\n')
    args.result.write_text(json.dumps(verify(engine,PrincipalReceiver(table)),indent=2)+'\n')