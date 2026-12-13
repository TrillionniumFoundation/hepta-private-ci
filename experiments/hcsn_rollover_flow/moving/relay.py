"""Two actual indexed boundary readings, normalized by the sender's base load."""
import json
import numpy as np
from scipy.integrate import solve_ivp
from .kernel import Moving
from .response import Cell
from theory.return_map import ReturnMap


class Relay:
    """Analytic Jacobian with respect to the two readings and receiver kappa."""
    def __init__(self,kappa=.001,power=8):
        if kappa<=0 or power not in (8,12):
            raise ValueError("Positive coupling and a supported power required")
        self.c=Moving(kappa=kappa)
        self.power=power
        self.x0=.05
        c=self.c
        self.rest,self.rest_k=self.quote(self.x0,derivative=True)
        self.unit=self.rest-c.B
        self.unit_k=self.rest_k-c.dB

    def quote(self,x,derivative=False):
        c=self.c
        v=np.exp(x)
        xfactor=1+c.kappa*c.b*v
        z=c.B*xfactor
        if derivative:
            return z,c.dB*xfactor+c.B*v*(c.b+c.kappa*c.db)
        return z

    def write(self,quotes,derivative=False):
        q=np.asarray(quotes,dtype=float)
        if q.shape[-1:]!=(2,) or not np.isfinite(q).all():
            raise ValueError("Expect two finite readings in the last dimension")
        z=(q-self.rest)/self.unit
        threshold=.017
        t=np.sum(z*z,axis=-1)/(2*threshold**2)
        p=self.power//2
        y=t**p
        pulse=.06*y/(1+y)
        if not derivative:
            return pulse
        weight=.06*p*t**(p-1)/((1+y)**2*threshold**2*self.unit)
        dq=z*weight[...,None]
        dk=-np.sum(dq*(self.rest_k+z*self.unit_k),axis=-1)
        return pulse,dq,dk


def fd(f,t,h):
    return (f(t-2*h)-8*f(t-h)+8*f(t+h)-f(t+2*h))/(12*h)


def check():
    cell=Cell(.001,True)
    model=ReturnMap(cell,16384)
    def samples(j):
        sol=solve_ivp(model.rhs,(0.,1052.),[cell.b+j,model.h0,0.],method="DOP853",
                      dense_output=True,max_step=.4,rtol=5.e-10,atol=2.e-12)
        assert sol.success
        t=np.linspace(959,1035,4097)
        return np.stack([np.array([sol.sol(t)[0],sol.sol(t+dt)[0]]).T for dt in (15.8,16.,16.2)])
    quiet=samples(.018)
    fire=samples(.05)
    rows=[]
    for power,eta in [(8,.0005),(12,.0006)]:
        gate=Relay(power=power)
        x=np.array([[.05,.05],[.067,.033],[.06,.07],[.03,.064],[-.14,.20]])
        q,send_k=gate.quote(x,derivative=True)
        y,dq,dk=gate.write(q,derivative=True)
        qgrad=np.array([fd(lambda v:gate.write(q+v*e),0.,2.e-5) for e in np.eye(2)]).T
        kgrad=fd(lambda k:Relay(k,power).write(q),.001,1.e-9)
        assert y[0]==0 and np.all(dq[0]==0) and dk[0]==0
        cancel=np.max(abs(np.sum(dq*send_k,axis=1)+dk))
        dq_err=np.max(abs(qgrad-dq)/(1+abs(dq)))
        dk_err=np.max(abs(kgrad-dk)/(1+abs(dk)))
        q_low=gate.quote(quiet)
        q_high=gate.quote(fire)
        # Exact box extrema for each sampled pair by monotonicity of squared distance.
        low_max=gate.write(q_low*(1+eta*np.where(q_low>=gate.rest,1.,-1.))).max()
        high_min=gate.write(np.clip(gate.rest,q_high*(1-eta),q_high*(1+eta))).min()
        assert cancel<1.e-8 and dq_err<1.e-7 and dk_err<1.e-7
        assert low_max<.018 and high_min>.05
        rows.append(dict(power=power,quote_error=eta,rest=gate.rest,unit=gate.unit,
                         pairs_per_state=int(fire.size//2),sample_low_max=low_max,
                         sample_high_min=high_min,read_gradient_scaled_error=dq_err,
                         receiver_kappa_scaled_error=dk_err,shared_kappa_cancellation=cancel))
    return rows


if __name__=='__main__':
    print(json.dumps(check(),indent=2,allow_nan=False))
