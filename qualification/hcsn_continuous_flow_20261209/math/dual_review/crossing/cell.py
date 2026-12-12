"""Cross-contact stationary controller with two distinct Gaussian population semantics."""
import os
os.sched_setaffinity(0,{0})
import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import ndtr,expit,logit,exprel,hyp1f1,roots_legendre
from ..check import debt,mu,D,r,recovery
from hidden_solve.deploy import Lean
alpha=1.5
star=-.010
lo,hi=-.016,-.004
risk_gain=.25*1.25
frozen_scale=3/(3.073292719238651*7.105173036860523)
value_gain=.25*frozen_scale

def norm(z):return np.exp(-.5*z*z)/np.sqrt(2*np.pi)
def split_grid(start,split,nodes):
    # Standard-normal integration over the active part, splitting at zero
    # and at the splice of the full financial source.
    lower=np.maximum(start,-12.)
    upper=np.maximum(12.,lower+np.maximum(2.,36./np.maximum(9.,lower+1.)))
    zero=np.clip(np.zeros_like(lower),lower,upper)
    cut=np.clip(split,lower,upper)
    edges=np.stack([lower,np.minimum(zero,cut),np.maximum(zero,cut),upper],axis=-1)
    m=.5*(edges[...,1:]+edges[...,:-1])
    h=.5*np.diff(edges,axis=-1)
    p,w=nodes
    z=(m[...,None]+h[...,None]*p).reshape(len(start),-1)
    wt=(h[...,None]*w).reshape(len(start),-1)*norm(z)
    return z,wt

class Cell:
    def __init__(self,n=32):
        f=Lean()
        self.b=f.b
        self.p=f.D
        self.T=f.T
        self.K0=f.k0
        self.lower=self.geo(hi)[0]
        self.width=self.geo(lo)[0]-self.lower
        self.gain=value_gain
        self.v=risk_gain
        self.base=self.b*np.exp(star)
        K,B,_,_=self.geo(star)
        self.bias=logit((K-self.lower)/self.width)-self.gain*B+self.v
        self.nodes=roots_legendre(n)
        def rhs(x,Y):
            return [Y[1],(r*Y[0]-mu*Y[1]-(debt(x,self.b)-recovery*self.b))/D]
        # Correction to the negative-side ODE extension on x>0.
        eq=solve_ivp(rhs,(0.,1.),[0.,0.],method='DOP853',rtol=5.e-13,atol=5.e-15,
                     max_step=.015,dense_output=True)
        assert eq.success
        self.sol=eq.sol

    def geo(self,c):
        z=(self.b*np.expm1(2.5*c)+2*self.p*np.expm1(3.5*c))/alpha
        stop=(2.5*self.b*np.expm1(c)+3.5*self.p*np.expm1(2*c))/alpha
        K=self.K0-stop+self.T*z
        Q=2.5*self.b*np.exp(c)+7*self.p*np.exp(2*c)
        Kc=-Q/alpha*(1-self.T*np.exp(alpha*c))
        return K,stop,Q,Kc

    def correction(self,y):
        active=y>0
        out=np.zeros((2,y.size))
        if np.any(active):
            assert y.max()<=1.
            out[:,active.ravel()]=self.sol(y[active])
        return out.reshape((2,)+y.shape)

    def expected_correction(self,x,width):
        if not width:return self.correction(x)
        z,w=split_grid(-x/width,np.zeros_like(x),self.nodes)
        v=x[:,None]+width*z
        out=self.correction(v)
        return np.sum(out*w[None,:,:],axis=-1)

    def channels(self,x,c,beta,width,extra,last=False):
        K,stop,Q,Kc=self.geo(c)
        d=x-c
        if not width:
            u=np.maximum(0.,d)
            Em=np.expm1(-alpha*u)
            Ep=np.expm1(u)
            Eq=np.expm1(2*u)
            z=1.+Em
            t=-(beta-alpha)*u
            v=exprel(t)
            p=z*(1.+alpha*u*v)
            px=-alpha*beta*z*u*v
            pb=-.5*alpha*z*u*u*hyp1f1(2.,3.,t) if last else None
        else:
            h=d/width
            def moment(j):
                return np.exp(j*d+.5*(j*width)**2)*ndtr(h+j*width)
            q=ndtr(h)
            I=moment(-alpha)
            Em=I-q
            Ep=moment(1.)-q
            Eq=moment(2.)-q
            z=1.+Em
            if beta==alpha:
                Ip=(alpha*width**2-d)*I-width*norm(h)
                p=1.+Em-alpha*Ip
                px=alpha*alpha*Ip
                pb=-.5*alpha*(width**2*I+(alpha*width**2-d)*Ip)
            else:
                J=moment(-beta)
                Jp=(beta*width**2-d)*J-width*norm(h)
                p=1.+(beta*Em-alpha*(J-q))/(beta-alpha)
                px=alpha*beta*(J-I)/(beta-alpha)
                pb=alpha*(J-I-(beta-alpha)*Jp)/(beta-alpha)**2
        b=self.b*np.exp(c)
        e=self.p*np.exp(2*c)
        A=stop+b*(Ep+Em/alpha)+e*(Eq+2*Em/alpha)+extra[0]
        Ax=b*(Ep-Em)+2*e*(Eq-Em)+extra[1]
        Ac=Q/alpha*z
        return K,Kc,A,Ax,Ac,p,px,pb

    def solve(self,x,beta,width=0.,bias=None):
        x=np.asarray(x,dtype=float).reshape(-1)
        assert width>=0 and beta>0
        if bias is None:bias=self.bias
        c=np.full_like(x,star)
        extra=self.expected_correction(x,width)
        for i in range(8):
            K,Kc,A,Ax,Ac,p,px,pb=self.channels(x,c,beta,width,extra,last=(i==7))
            z=expit(bias+self.gain*A-self.v*p)
            L=self.width*z*(1-z)
            F=K-self.lower-self.width*z
            Fc=Kc-L*(self.gain*Ac+self.v*px)
            assert np.all(Fc<-200.)
            if i<7:c=c-F/Fc
        assert np.max(abs(F))<2e-10 and c.min()>=lo-1e-11 and c.max()<=hi+1e-11
        cx=L*(self.gain*Ax-self.v*px)/Fc
        cb=-L*self.v*pb/Fc
        cz=L/Fc
        if not width and bias==self.bias:
            stopped=x<=star
            c[stopped]=star
            cx[stopped]=cb[stopped]=0.
        money=self.b*np.exp(c)
        out=dict(delta=self.base*np.expm1(c-star),xgrad=money*cx,beta_grad=money*cb,
                 bias_grad=money*cz,contact=c,residual=abs(F))
        if width:
            h=(c-x)/width
            out.update(stop=ndtr(h),stop_x=norm(h)*(cx-1)/width,stop_beta=norm(h)*cb/width)
        else:
            out.update(stop=(x<=c).astype(float),stop_beta=np.zeros_like(x))
        return out

    def individual(self,x,beta,width):
        assert width>0
        x=np.asarray(x,dtype=float).reshape(-1)
        h=(star-x)/width
        z,w=split_grid(h,-x/width,self.nodes)
        y=x[:,None]+width*z
        use=w>0
        active=self.solve(y[use],beta) if np.any(use) else {k:np.empty(0) for k in ("delta","xgrad","beta_grad")}
        result={}
        for k in ('delta','xgrad','beta_grad'):
            part=np.zeros_like(w)
            part[use]=active[k]*w[use]
            result[k]=part.sum(1)
        result.update(stop=ndtr(h),stop_x=-norm(h)/width,stop_beta=np.zeros_like(x))
        return result

    def expansion(self,beta):
        K,B,Q,Kc=self.geo(star)
        z=(K-self.lower)/self.width
        L=self.width*z*(1-z)
        den=-Kc+L*self.gain*Q/alpha
        M=L*(self.gain*Q+self.v*alpha*beta)/den
        Mb=L*self.v*alpha/den
        return dict(curvature=M,shape_coefficient=Mb,money_curvature=M*self.base,
                    money_shape_coefficient=Mb*self.base,bias_derivative=-L/den)

