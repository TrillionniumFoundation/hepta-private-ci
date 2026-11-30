"""Independent SciPy variational solver for the preregistered current-driven neuron."""
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicHermiteSpline


# Shared seven physiological parameters are followed by auxiliary coordinates
# splitting the reference, initial-state and readout paths of u0.
PARAMETERS=("a","epsilon","eta","gain","u_ref","scale","duration","u_initial","u_read")


class Reference:
    def __init__(self,table):
        with np.load(table,allow_pickle=False) as data:
            equity=data["equity"];slope=data["slope"]
            assert equity.shape==slope.shape==(2049,)
            self.gamma=float(data["gamma"])
            self.equity=CubicHermiteSpline(np.linspace(0.,4.,len(equity)),equity,slope)
            self.equity_slope=self.equity.derivative()

    def prices(self,arm,u):
        q=np.tanh(u/4.)
        z=4.*q
        dz=1.-q*q
        if arm=="generic":
            h=np.tanh(z);dh=(1.-h*h)*dz
            x=max(-z,0.)
            e=x*x/(1.+x)
            de=-x*(2.+x)/(1.+x)**2*dz
        else:
            if z<0.:
                h=np.expm1(self.gamma*z)/self.gamma;dh=np.exp(self.gamma*z)*dz
                e=float(self.equity(-z));de=-float(self.equity_slope(-z))*dz
            else:
                h=-np.expm1(-z);dh=np.exp(-z)*dz;e=0.;de=0.
            if arm=="off_put":h=0.;dh=0.
            elif arm!="full":raise ValueError(arm)
        return h,e,dh,de

    def rhs(self,arm,theta,current):
        a,eps,eta,gain,ref,scale,dur,u_initial,u_read=theta
        h0,e0,dh0,de0=self.prices(arm,ref)
        def evaluate(_,extended):
            u,w=extended[:2]
            h,e,dh,de=self.prices(arm,u)
            f=np.array([a*(h-h0)-(u-ref)-w+gain*current/100.,
                        eps*(eta*(u-ref)-e+e0)])
            if len(extended)==2:return dur*f
            j=np.array([[a*dh-1.,-1.],[eps*(eta-de),0.]])
            b=np.zeros((2,len(PARAMETERS)))
            b[:,0]=(h-h0,0.);b[:,1]=(0.,eta*(u-ref)-e+e0)
            b[:,2]=(0.,eps*(u-ref));b[:,3]=(current/100.,0.)
            b[:,4]=(1.-a*dh0,eps*(de0-eta))
            # d/d(duration) of duration*f at fixed state.
            dstate=dur*(j@extended[2:].reshape(2,-1)+b)
            dstate[:,6]+=f
            return np.r_[dur*f,dstate.ravel()]
        return evaluate

    def simulate(self,arm,params,current,method="DOP853",steps=2,tangent=True,split=None):
        p=np.asarray(params,dtype=float)
        theta=np.r_[p,p[4],p[4]]
        if split is not None:theta[[4,7,8]]=split
        initial=np.array([theta[7],0.])
        if tangent:
            start=np.zeros((2,len(PARAMETERS)));start[0,7]=1.
            y=np.r_[initial,start.ravel()]
        else:y=initial
        entire=[]
        for stimulus in current:
            rhs=self.rhs(arm,theta,stimulus)
            if method=="DOP853":
                res=solve_ivp(rhs,(0.,1.),y,method="DOP853",rtol=1e-10,atol=2e-12)
                assert res.success
                y=res.y[:,-1]
            else:
                dt=1./steps
                for _ in range(steps):
                    k1=rhs(0.,y)
                    if method=="euler":incr=k1
                    elif method=="midpoint":incr=rhs(0.,y+0.5*dt*k1)
                    elif method=="heun":incr=.5*(k1+rhs(0.,y+dt*k1))
                    elif method=="rk4":
                        k2=rhs(0.,y+.5*dt*k1);k3=rhs(0.,y+.5*dt*k2);k4=rhs(0.,y+dt*k3)
                        incr=(k1+2*k2+2*k3+k4)/6.
                    else:raise ValueError(method)
                    y=y+dt*incr
            entire.append(y.copy())
        all_y=np.stack(entire)
        offset=theta[5]*(all_y[:,0]-theta[8])
        if not tangent:return all_y[:,:2],offset,None
        sens=all_y[:,2:].reshape(len(current),2,len(PARAMETERS))
        deriv=theta[5]*sens[:,0,:].copy()
        deriv[:,5]+=all_y[:,0]-theta[8]
        deriv[:,8]-=theta[5]
        return all_y[:,:2],offset,deriv


def packed_derivatives(independent):
    out=independent[:,:7].copy()
    out[:,4]+=independent[:,7]+independent[:,8]
    return out


def synthetic_input():
    return np.array([0.,0.,35.,35.,35.,-55.,-55.,0.,95.,95.,95.,95.,-70.,-70.,0.,18.,18.,0.,0.,0.,120.,-35.,0.,0.])


def synthetic_loss(volts,derivatives=None):
    n=len(volts);t=np.arange(n);target=.7*np.sin(t*.43)+.32*np.cos(t*.19)
    mask=t%4!=1
    diff=volts[mask]-target[mask]
    value=float(np.mean(diff**2))
    if derivatives is None:return value
    return value,2*np.mean(diff[:,None]*derivatives[mask],axis=0)
