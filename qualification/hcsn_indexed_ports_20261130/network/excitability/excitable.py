"""Two exactly matched diffusion regimes in a common Lamperti price coordinate."""
from dataclasses import dataclass
from pathlib import Path
import argparse
import json
import sys
import numpy as np
from scipy.integrate import quad
from scipy.linalg import solve_banded
from scipy.special import hyp1f1,pbdv,erfcx

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from native_credit import NativeReceiver


@dataclass(frozen=True)
class Excitable:
    threshold: float = .75
    rest: float = 1.65
    up: float = 2.4
    down: float = 1.8
    noise: float = .80

    def __post_init__(self):
        if not 0 < self.threshold < self.rest or min(self.up,self.down,self.noise)<=0:
            raise ValueError('ordered positive thresholds, rate constants and noise required')

    @property
    def switch(self):
        return (self.up*self.threshold + self.down*self.rest)/(self.up+self.down)

    def g(self,z):
        return np.where(z<=self.switch,self.up*(z-self.threshold),self.down*(self.rest-z))

    def lower(self,z,q):
        k=self.up; d=np.asarray(z)-self.threshold
        t=-k*d**2/self.noise**2;dt=-2*k*d/self.noise**2
        a=-q/(2*k);b=(1-q/k)/2
        value0=hyp1f1(a,.5,t);value1=d*hyp1f1(b,1.5,t)
        derivative0=dt*2*a*hyp1f1(a+1,1.5,t)
        derivative1=hyp1f1(b,1.5,t)+d*dt*(b/1.5)*hyp1f1(b+1,2.5,t)
        return np.array([value0,value1]),np.array([derivative0,derivative1])

    def upper(self,z,q):
        dy=np.sqrt(2*self.down)/self.noise;y=dy*(np.asarray(z)-self.rest)
        d,dp=pbdv(-q/self.down,y)
        scale=np.exp(.25*y*y)
        return scale*d,dy*scale*(dp+.5*y*d)

    def transform(self,z,q):
        if q<=0:raise ValueError('positive transform argument required')
        a,_=self.lower(0.,q); b,bp=self.lower(self.switch,q);h,hp=self.upper(self.switch,q)
        coeff=np.linalg.solve([[a[0],a[1],0.],[b[0],b[1],-h],[bp[0],bp[1],-hp]],[1.,0.,0.])
        z=np.asarray(z);answer=np.empty(z.shape);inside=z<=self.switch
        if np.any(inside):answer[inside]=coeff[:2]@self.lower(z[inside],q)[0]
        if np.any(~inside):answer[~inside]=coeff[2]*self.upper(z[~inside],q)[0]
        return answer

    def mean(self,z):
        # Natural boundary at infinity. The upper Gaussian tail is computed via erfcx.
        c=self.switch;v=self.noise**2
        slope=self.up;decay=self.down
        def B0(y):return slope*(y-self.threshold)**2/v
        high_c=np.sqrt(np.pi*v/decay)*erfcx(np.sqrt(decay/v)*(c-self.rest))/2
        def inner_scaled(y):
            if y>=c:
                return np.sqrt(np.pi*v/decay)*erfcx(np.sqrt(decay/v)*(y-self.rest))/2
            return quad(lambda t:np.exp(B0(t)-B0(y)),y,c,epsabs=2e-11)[0]+np.exp(B0(c)-B0(y))*high_c
        return (2/v)*quad(inner_scaled,0.,z,points=[c] if z>c else None,epsabs=2e-10)[0]

    def reset_laplace(self,z,zreset,q,refractory,n):
        if n<1 or refractory<0:raise ValueError('positive count and nonnegative refractory required')
        return self.transform(z,q)*(np.exp(-q*refractory)*self.transform(zreset,q))**(n-1)


def fd(cell,process,n,upper,q,zpoints):
    x=np.linspace(0,upper,n+1);dx=x[1]
    u=x[1:-1];v,_=cell.fields(u);vp=4*(.025*cell.e(u,1)+.018*cell.factor*cell.l(u,1))
    eps2=process.noise**2
    b=np.sqrt(v)*process.g(cell.z(u))+eps2*vp/4;v=eps2*v
    low=.5*v/dx**2-.5*b/dx;hi=.5*v/dx**2+.5*b/dx
    assert min(low.min(),hi.min())>0
    A=np.zeros((3,n-1));A[0,1:]=-hi[:-1];A[1]=low+hi+q;A[2,:-1]=-low[1:]
    # Reflect at a remote upper physical margin. Check both a farther cap and a finer grid.
    A[1,-1]-=hi[-1]
    rhs=np.zeros(n-1)
    if q==0:rhs[:]=1.
    else:rhs[0]=low[0]
    ans=solve_banded((1,1),A,rhs)
    return np.interp(zpoints,cell.z(x),np.r_[1. if q>0 else 0.,ans,ans[-1]])


def verify(args):
    cell=NativeReceiver(json.loads(args.table.read_bytes()),'native')
    r=Excitable();z=np.array([.25,.50,.74,.75,.76,1.05,r.switch,1.45,1.65,2.2,3.])
    checks=[];m=np.array([r.mean(zi) for zi in z])
    for q in [.03,.30,1.,4.,9.]:
        exact=r.transform(z,q);lo=fd(cell,r,3000,3.,q,z);hi=fd(cell,r,6000,3.,q,z);far=fd(cell,r,8000,4.,q,z)
        checks.append(dict(q=q,exact=exact.tolist(),FD_max_error_coarse=abs(lo-exact).max(),
            FD_max_error_fine=abs(hi-exact).max(),FD_max_error_far=abs(far-exact).max(),
            solution_minmax=[float(exact.min()),float(exact.max())]))
    eps=1e-6;dm=(r.transform(z,eps)-r.transform(z,2*eps))/eps
    # Richardson extrapolate around 0 to remove the leading quadratic-transform error.
    e1=(1-r.transform(z,eps))/eps;e2=(1-r.transform(z,2*eps))/(2*eps);dm=2*e1-e2
    mf=fd(cell,r,8000,4.,0.,z)
    contrast=[]
    for margin in [.25,.50,.74,.75,.76,1.05,1.65,2.2]:
        hit=np.log(r.threshold/(r.threshold-margin))/r.up if margin<r.threshold else None
        contrast.append(dict(z=margin,deterministic_hit=hit,deterministic_destination='wall' if margin<r.threshold else ('unstable threshold' if margin==r.threshold else 'rest'),discounted_hit=float(r.transform(margin,1.)),mean_hit=r.mean(margin)))
    # Brownian trajectory sampling is independent of special functions and the price-space solver.
    rng=np.random.default_rng(81306);mc=[]
    for dt in [.005,.0025]:
        n=18000;q=1.;time_limit=12.;xp=np.full(n,1.05);hit_time=np.full(n,np.inf);record=[];reset=float(cell.z(.20));refr=.08
        for k in range(int(time_limit/dt)):
            active=np.isinf(hit_time);old=xp[active]
            if not len(old):break
            new=old+r.g(old)*dt+r.noise*np.sqrt(dt)*rng.normal(size=len(old))
            crosses=(new<=0)|(rng.random(len(old)) < np.exp(np.minimum(0.,-2*old*new/(dt*r.noise**2))))
            idx=np.flatnonzero(active);xp[idx]=new
            hit_time[idx[crosses]]=(k+.5)*dt
        pay=np.exp(-q*hit_time);mc.append(dict(dt=dt,n=n,hits=int(np.isfinite(hit_time).sum()),Laplace=pay.mean(),
            standard_error=pay.std(ddof=1)/np.sqrt(n),reference=float(r.transform(1.05,q)),truncation_upper_bound=np.exp(-q*time_limit)))
    result=dict(params=vars(r),switch=r.switch,points=z.tolist(),transforms=checks,mean_exact=m.tolist(),mean_fd_error=abs(m-mf).max(),
        mean_transform_derivative_error=abs(m-dm).max(),deterministic_basins=contrast,mc=mc,
        nth_discounted_spikes=[float(r.reset_laplace(1.05,float(cell.z(.2)),1.,.08,n)) for n in [1,2,3,5]],
        physical_threshold=float(np.interp(r.threshold,cell.z(np.linspace(0,3,50001)),np.linspace(0,3,50001))),
        physical_rest=float(np.interp(r.rest,cell.z(np.linspace(0,3,50001)),np.linspace(0,3,50001))))
    assert max(c['FD_max_error_far'] for c in checks)<1.5e-5
    assert abs(m-mf).max()<.0005 and abs(m-dm).max()<.001
    for trial in mc:assert abs(trial['Laplace']-trial['reference'])<5*trial['standard_error']+.002
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('table',type=Path);p.add_argument('output',type=Path)
    verify(p.parse_args())
