"""Full historical derivatives with O(n) cached one-dimensional fields."""
import numpy as np
from scipy.special import erf
from . import stream as S,history as H,knot_v2 as K


def constants(p,b,dt):
    """Return the entire initial-law map, current-site terms, and lag-only reset."""
    D,r,c,L,a,d=p[:6]
    k=np.sqrt(r/D)
    eta=np.exp(-r*d)
    phi=lambda x:np.cosh(k*(L-x))
    g=lambda x:(x-c+np.sinh(k*(L-x))/k)/r
    B=phi(b)-eta*phi(a)
    alpha=-np.tanh(.5*k*(L-b))/(r*k)
    n=len(b)-1
    t=dt*np.arange(n+1)
    lag=t[:,None]-np.r_[0.,H.COHORTS]
    gate=lag>1.e-12
    heat_inv=np.zeros_like(lag,dtype=np.result_type(p,b,float))
    heat_inv[gate]=1./(4*D*lag[gate])
    x1=(b[:,None]-a)**2
    x2=(2*L-b[:,None]-a)**2
    J=(np.exp(-x1*heat_inv)+np.exp(-x2*heat_inv))*np.sqrt(heat_inv/np.pi)
    J/=((4/3)*np.sqrt(dt)/np.sqrt(4*np.pi*D))
    def periods(u):
        val=np.exp(r*u)*g(a)
        mask=u.real>1e-12
        s=u[mask]
        z=L-a
        sig=2*np.sqrt(D*s)
        arg=z/sig
        mean=L-c-z*erf(arg)-sig/np.sqrt(np.pi)*np.exp(-arg**2)
        sh=.5*np.exp(r*s)*(np.exp(k*z)*erf(arg+.5*k*sig)+np.exp(-k*z)*erf(-arg+.5*k*sig))
        val[mask]=(mean+sh/k)/r
        return val
    G=periods(lag)+.5*dt*(eta*g(a)-g(b)[:,None])*J
    Z=np.exp(r*lag)*phi(a)-.5*dt*B[:,None]*J
    C=G+alpha[:,None]*Z-(g(b)+alpha*phi(b))[:,None]
    W=(lag< -1.e-12).astype(float)+.5*dt*J
    M=np.stack((J,W,C,Z/B[:,None]),axis=1)
    v=.5*dt*(eta*g(a)-g(b)-alpha*B)
    reset=dt*periods(t[1:-1]-d)+K.correction(n,dt,p)[::-1]
    return M,B,alpha,v,reset


class AnalyticRows:
    def __init__(self,p,dt,initial,b,y):
        self.p=p.copy()
        self.dt=dt
        self.b=b
        self.y=y
        self.n=n=len(b)-1
        self.M,self.B,self.alpha,self.v,self.reset=constants(p,b,dt)
        h=1e-27
        partials=[]
        for j in range(7):
            arrays=constants(p+1j*h*H.EYE[j] if j<6 else p,b if j<6 else b+1j*h,dt)
            M,B,A,V,R=[v.imag/h for v in arrays]
            partials.append((M@initial,B,A,V,R))
        self.dM,self.dB,self.da,self.dv,self.dr=[np.stack(v,axis=-1) for v in zip(*partials)]
        D,r,c,L,a,d=p[:6]
        self.k=np.sqrt(r/D)
        self.diag=diag=(4/3)*np.sqrt(dt)/np.sqrt(4*np.pi*D)
        t=self.time=dt*np.arange(1,n)
        aa,bb=np.sqrt(np.arange(1,n+1)),np.sqrt(np.arange(n))
        left=2/3*(aa-bb)**2*(aa+2*bb)*np.sqrt(dt)
        right=2*(aa-bb)*np.sqrt(dt)-left
        self.wabs=-(left[:-1]+right[1:])/np.sqrt(4*np.pi*D)/diag
        self.abs_inv=1/(4*D*t)
        self.reset_inv=np.zeros_like(t)
        take=t-d>1.e-12
        self.reset_inv[take]=1/(4*D*(t[take]-d))
        self.wreset=dt*np.sqrt(self.reset_inv/np.pi)/diag
        self.factor=np.exp(r*t)
        self.sig=2*np.sqrt(D*t)
        self.phi=np.exp(self.k*(L-b))
        u=d/dt-np.arange(1,n)
        self.capacity=dt*np.where(u<0,.5*np.maximum(u+1,0.)**2,1-.5*np.maximum(1.-u,0.)**2)
        self.dcap=np.maximum(1.-abs(u),0.)

    def __getitem__(self,i):
        if i<0 or i>self.n:raise IndexError(i)
        cohort=self.M[i,:,1:]-self.M[i,:,[0]].T
        jac=self.dM[i].copy()
        if i<2:
            return cohort,np.zeros((4,0)),np.zeros((4,0)),jac[:,6],jac[:,:6]
        dt=self.dt
        D,r,c,L,a,d=self.p[:6]
        k=self.k
        old=slice(i-1,0,-1)
        lag=slice(0,i-1)
        J=self.y[old,0]
        prev=self.b[old]
        wall=self.b[i]
        t=self.time[lag]

        def heat(y,inv,w):
            u=wall-y
            v=2*L-wall-y
            p=w*np.exp(-u*u*inv)
            q=w*np.exp(-v*v*inv)
            su=-2*u*inv*p
            sv=-2*v*inv*q
            # w / diag is independent of D. Only the exponent contributes.
            scaled=(p*u*u+q*v*v)*inv
            return p+q,su-sv,-su-sv,2*sv,scaled

        ja,wa,ba,la,da=heat(prev,self.abs_inv[lag],self.wabs[lag])
        jr,wr,ar,lr,dr=heat(a,self.reset_inv[lag],self.wreset[lag])
        event=ja+jr
        de=np.zeros(7)
        de[0]=((da+dr)@J)/D
        de[3]=(la+lr)@J
        de[4]=ar@J
        de[5]=((.5*jr-dr)*self.reset_inv[lag])@J*(4*D)
        de[6]=(wa+wr)@J

        # Truncated-Gaussian terms. The explicit scale derivatives of
        # mean and sinh/k cancel at k^2 D=r, retaining k and r only.
        z=L-prev
        mult=self.factor[lag]
        sig=self.sig[lag]
        arg=z/sig
        zeta=self.phi[old]
        plus=.5*mult*zeta*erf(arg+.5*k*sig)
        minus=.5*mult/zeta*erf(.5*k*sig-arg)
        sh=(plus+minus)/k
        diff=plus-minus
        normal=erf(arg)
        tail=sig/np.sqrt(np.pi)*np.exp(-arg**2)
        value=(L-c-z*normal-tail+sh)/r
        dk=(z*diff+tail-sh)/(r*k)
        dz=(diff-normal)/r
        dvalue=np.zeros(7)
        dvalue[0]=-k/(2*D)*(dk@J)
        dvalue[1]=((sh*t-value)/r+k/(2*r)*dk)@J
        dvalue[2]=-J.sum()/r
        dvalue[3]=(1/r+dz)@J
        dG=J@self.dr[lag]-dt*dvalue
        G=self.reset[lag]-dt*value
        Z=-dt*mult*self.B[old]
        dZ=np.zeros(7)
        dZ[:6]=-dt*((mult*J)@self.dB[old,:6])
        dZ[1]+=(Z*t)@J
        zsum=Z@J
        gate=self.alpha[i]
        den=self.B[i]
        v=self.v[i]

        # Arbitrarily perturbed past rates. J_i has already been eliminated.
        E=np.stack((event,self.capacity[lag]+.5*dt*event,
                    G+gate*Z+v*event,Z/den-.5*dt*event))
        # Earlier wall positions affect only the corresponding old terms.
        dbZ=-dt*mult*self.dB[old,6]
        dbG=dt*dz
        O=np.stack((ba,.5*dt*ba,dbG+gate*dbZ+v*ba,dbZ/den-.5*dt*ba))*J
        jac[0]+=de
        jac[1]+=.5*dt*de
        jac[1,5]+=self.dcap[lag]@J
        jac[2]+=dG+gate*dZ+zsum*self.da[i]+v*de+(event@J)*self.dv[i]
        jac[3]+=dZ/den-zsum*self.dB[i]/den**2-.5*dt*de
        return cohort,E[:,::-1],O[:,::-1],jac[:,6],jac[:,:6]


def simulate(p,w,q0,x,*,prescribed=False,derivative=True):
    a=S.simulate(p,w,q0,x,prescribed=prescribed,derivative=False)
    if derivative:
        b=H.barrier(a.q)[0]
        a.coeff=AnalyticRows(p,H.T/len(x),np.r_[1.-sum(w),w],b,a.y)
    return a

