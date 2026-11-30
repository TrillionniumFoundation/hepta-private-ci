"""No dataset input. Independent killed-density quadrature and contract ODE reference."""
from functools import lru_cache
import json
import math
import numpy as np
from scipy.integrate import quad, solve_ivp
from scipy.special import erfcx, expit, ndtr
import torch

R=.08;SIG=.23;MU=.08-.02-.23**2/2;T=.25;VOL=SIG*math.sqrt(T)
GRID=np.array([.075,.225,.375,.525]);CUTS=(0,.15,.30,.45,np.inf)
SQRT=math.sqrt(2*math.pi)

def integrate(f,lo,hi):
    return quad(f,lo,hi,epsabs=2e-13,epsrel=8e-13,limit=160)[0]

@lru_cache(maxsize=100000)
def row_kernel(x,v):
    """Stable killed heat density: absorbing factor is independent of drift."""
    def integrand(z):
        return math.exp(-.5*((z-x-v*T)/VOL)**2)/(VOL*SQRT)*(-math.expm1(-2*x*z/(SIG**2*T)))
    bins=np.array([integrate(integrand,lo,hi) for lo,hi in zip(CUTS[:-1],CUTS[1:])])
    deriv=np.array([integrate(lambda z:(z-x-v*T)/SIG**2*integrand(z),lo,hi) for lo,hi in zip(CUTS[:-1],CUTS[1:])])
    return np.r_[1-bins.sum(),bins],np.r_[-deriv.sum(),deriv]

def h(x,q):
    if x==0:return 1.
    # Substitution u=x/(sigma sqrt(t)), one-year debt maturity.
    return integrate(lambda u:2/SQRT*math.exp(-.5*(u+MU*x/(SIG**2*u))**2-q*x*x/(SIG*SIG*u*u)),x/SIG,np.inf)

def moment(q,eta):
    a=eta+MU/SIG**2
    def kernel(u):
        g=a*SIG*u
        return 2*SIG/SQRT*math.exp(-.5*(MU*u/SIG)**2-q*u*u)*(1-g*math.sqrt(math.pi/2)*erfcx(g/math.sqrt(2)))
    return integrate(kernel,0,1)

def quote(factor):
    eta=(-MU+math.sqrt(MU**2+2*SIG**2*R))/SIG**2
    gamma=(MU+math.sqrt(MU**2+2*SIG**2*R))/SIG**2
    f=moment(0.,eta);g=moment(.09,eta)
    p=61.68*factor;c=6.39;coupon=c/.09
    forward=math.exp(-.09)*(p-coupon);c0=-.73*c+coupon+forward-p
    wall=(-c0/eta+forward*f+coupon*g)/(.02/(eta-1)+.6*g)
    def ode(x,state):
        cash=.02*wall*math.exp(x)+c0-forward*h(x,0)+(.6*wall-coupon)*h(x,.09)
        return [state[1],2*(R*state[0]-MU*state[1]-cash)/SIG**2]
    sol=solve_ivp(ode,(0,GRID[-1]),[0.,0.],t_eval=GRID,method='DOP853',rtol=2e-12,atol=1e-13)
    assert sol.success
    e,dx=sol.y
    put=wall/gamma*np.exp(-gamma*GRID)
    return wall,np.stack((e,put),axis=1),dx

def run(model,quotes):
    torch.set_num_threads(1);torch.manual_seed(6143)
    cell=model.PricedCell(3,False,quotes)
    arr=np.unique(np.r_[np.linspace(-3.98,3.98,65),-3.875,0.,.125,2.25,
                         np.random.default_rng(641).uniform(-4,4,130)])
    v=torch.tensor(arr,dtype=torch.float32,requires_grad=True).reshape(-1,1)
    p=cell.transfer(v)[:,0]
    grad=np.empty((len(v),4,5));ref=np.empty_like(grad);slope=np.empty_like(grad)
    for i,x in enumerate(GRID):
        for j in range(5):
            grad[:,i,j]=torch.autograd.grad(p[:,i,j].sum(),v,retain_graph=True)[0].detach().numpy()[:,0]
        for k,vv in enumerate(v.detach().double().reshape(-1).tolist()):
            ref[k,i],slope[k,i]=row_kernel(float(x),vv)
    raw=p.detach().double().numpy()
    base=np.max(abs(raw-ref));dg=np.max(abs(grad-slope))
    assert base<1e-4 and dg<.04 and raw.min()>=0 and np.max(abs(raw.sum(-1)-1))<2e-7
    cut=torch.tensor([[-5.],[-4.],[4.],[5.]],requires_grad=True)
    pc=cell.transfer(cut)[:,:,0,0];gc=torch.autograd.grad(pc.sum(),cut)[0].reshape(-1).tolist()
    vals=[quote(t) for t in (.72,1.28)]
    exact=np.stack([r[1] for r in vals])
    errors=abs(exact-np.array(quotes));assert np.max(errors)<1e-5
    interior=0.
    for a in (.15,.5,.85):
        w,q,_=quote(.72+.56*a)
        interior=max(interior,float(abs(q-((1-a)*exact[0]+a*exact[1])).max()))
    assert interior<1e-8
    gain=(vals[1][0]-vals[0][0])/(vals[1][0]+vals[0][0]);assert abs(gain-model.GAIN)<1e-8
    # Directly advance three live distributions using exact density and new random drives.
    cell=cell.double();rng=np.random.default_rng(641)
    seq=rng.normal(0,.6,(1,5,3));mask=np.array([[True,True,False,True,True]])
    rec=cell.recurrence.weight.detach().numpy()
    gn=np.logaddexp(0,cell.gains.detach().numpy());mix=cell.mix.detach().numpy()
    def manual(x):
        live=np.tile([0.,.5,.5,0.],(3,1));reset=live[0].copy()
        fired=np.zeros(3);wall=fired.copy();equity,put=(reset@exact.mean(0)).reshape(2,1)*np.ones((1,3));out=np.zeros(3);me=0.
        for t,frame in enumerate(x[0]):
            if not mask[0,t]:continue
            drive=np.tanh(frame+rec@wall+.25*fired);nw=np.log1p(model.GAIN*drive)
            center=(live@GRID)/np.maximum(live.sum(1),1e-9)
            drift=MU-.7*drive+gn[0]*np.tanh(equity/20)*(.30-center)-gn[1]*np.tanh(put/20)+(wall-nw)/T
            table=np.stack([[row_kernel(float(g),float(u))[0] for g in GRID] for u in drift]);next=(live[:,:,None]*table).sum(1)
            live=next[:,1:]+fired[:,None]*reset;fired=next[:,0];wall=nw
            me=max(me,float(abs(live.sum(1)+fired-1).max()))
            q=exact[0]+(drive[:,None,None]+1)/2*(exact[1]-exact[0]);equity,put=(live[:,:,None]*q).sum(1).T
            out+=mix[0]*wall/model.GAIN+mix[1]*fired+mix[2]*np.tanh(equity/20)+mix[3]*np.tanh(put/20)
        return out/mask.sum(),me
    x=torch.tensor(seq,requires_grad=True);m=torch.tensor(mask);z=cell(x,m)[0]
    direction=rng.normal(size=seq.shape);direction/=np.linalg.norm(direction);coef=np.array([.3,-.7,1.2])
    grad_x=torch.autograd.grad(z@torch.from_numpy(coef),x)[0];actual=float((grad_x*torch.from_numpy(direction)).sum())
    step=1e-5
    fd=(manual(seq+step*direction)[0]-manual(seq-step*direction)[0])@coef/(2*step)
    mz,me=manual(seq);out_err=float(abs(z.detach().numpy()-mz).max());full_grad=float(abs(fd-actual))
    assert out_err<3e-5 and full_grad<2e-4
    return dict(sampled_drifts=len(arr),atoms=4,outputs=5,max_abs_transport_probability=float(base),
        max_abs_transport_drift_derivative=float(dg),mass_sum_max=float(abs(raw.sum(-1)-1).max()),
        mass_grad_sum_max=float(abs(grad.sum(-1)).max()),min_probability=float(raw.min()),
        hit_derivative_at_minus5_minus4_plus4_plus5=gc,endpoint_walls=[v[0] for v in vals],
        raw_quote_max_abs_by_channel=errors.max((0,1)).tolist(),interpolated_quote_max_error=interior,
        wall_gain_error=abs(gain-model.GAIN),manual_recurrent_readout_max_error=out_err,
        manual_recurrent_direction_derivative_error=full_grad,exact_recurrent_mass_error=me,
        derivative_of_equity_by_grid=[v[2].tolist() for v in vals])
