"""Independent backward PDE for the actual transformed drift with two time-dependent boundary values."""
import json
from pathlib import Path
import argparse
import numpy as np
from scipy.integrate import quad
from scipy.linalg import solve_banded
from scipy.special import ndtr


def hit(x,t,mu):
    if t<=0:return np.zeros_like(x),np.zeros_like(x)
    sd=np.sqrt(t);A=(-x-mu*t)/sd;B=(-x+mu*t)/sd
    img=np.exp(-2*mu*x)
    F=ndtr(A)+img*ndtr(B)
    dx=-2*img*(np.exp(-.5*B*B)/np.sqrt(2*np.pi*t)+mu*ndtr(B))
    return F,dx


def theory(x,T,mu,early,late):
    f,_=hit(np.array([x]),T,mu);e,_=hit(np.array([x]),T/2,mu)
    f,e=f[0],e[0];Z=1-f+early*e+late*(f-e)
    def killed(y):
        return np.exp(-.5*(y-x-mu*T)**2/T-y)/np.sqrt(2*np.pi*T)*(-np.expm1(-2*x*y/T))
    w=quad(killed,0,x+abs(mu)*T+14*np.sqrt(T),epsabs=2e-13,epsrel=2e-13)[0]/Z
    return np.array([early*e/Z,late*(f-e)/Z,w,(1-f)/Z])


def finite(x0,T,mu,early,late,cap,h,nt):
    # Physical in the volatility-normalized coordinate; this solver uses local b^h,
    # absorbing boundary conditions and no first-passage response as output.
    n=int(round(cap/h));x=np.linspace(0,cap,n+1);h=x[1];xx=x[1:-1];dt=T/nt
    U=np.zeros((n-1,4));U[:,2]=np.exp(-xx);U[:,3]=1.
    def edge(t,lower):
        if not lower:return np.array([0.,0.,np.exp(-cap),1.])
        return np.array([float(t<=T/2),float(t>T/2),0.,0.])
    for step in range(nt):
        # The harmonic function sees exactly the time remaining to each segment end.
        remain=(step+.5)*dt;t=T-remain
        Ft,dFt=hit(xx,remain,mu)
        Fe,dFe=hit(xx,max(0.,T/2-t),mu)
        hh=1+(late-1)*Ft+(early-late)*Fe
        grad=(late-1)*dFt+(early-late)*dFe
        b=mu+grad/hh
        down=.5/h**2-b/(2*h);up=.5/h**2+b/(2*h);diag=-np.ones(len(xx))/h**2
        # Rannacher damping in the first two steps following each boundary jump.
        alpha=1. if step in (0,1,nt//2,nt//2+1) else .5
        left=edge(t,True);right=edge(t,False)
        rhs=(1+(1-alpha)*dt*diag[:,None])*U
        rhs[1:]+=(1-alpha)*dt*down[1:,None]*U[:-1]
        rhs[:-1]+=(1-alpha)*dt*up[:-1,None]*U[1:]
        rhs[0]+=dt*down[0]*left;rhs[-1]+=dt*up[-1]*right
        band=np.zeros((3,len(xx)));band[1]=1-alpha*dt*diag
        band[0,1:]=-alpha*dt*up[:-1];band[2,:-1]=-alpha*dt*down[1:]
        U=solve_banded((1,1),band,rhs,check_finite=False)
    return np.array([np.interp(x0,xx,U[:,j]) for j in range(4)])


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();out=[]
    for x,mu,u,v in [(.60,-.25,2.1,2.1),(.80,.12,.45,3.4),(.35,-.4,5.2,.3),(.9,.33,1.,1.)]:
        exact=theory(x,1.,mu,u,v);rows=[]
        for cap,h,nt in [(8.,.025,400),(8.,.0125,800),(8.,.00625,1600),(10.,.00625,1600)]:
            z=finite(x,1.,mu,u,v,cap,h,nt)
            rows.append(dict(cap=cap,dx=h,dt=1/nt,probabilities=z.tolist(),error=float(abs(z-exact).max())))
        out.append(dict(start=x,mu=mu,early=u,late=v,analytic=exact.tolist(),grid=rows))
    a.output.write_text(json.dumps(out,separators=(',',':'))+'\n')
    print([(s['grid'][0]['error'],s['grid'][-1]['error']) for s in out])


if __name__=='__main__':main()
