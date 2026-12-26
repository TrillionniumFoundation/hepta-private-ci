"""Positive continuous reset flux and explicit log-rate derivatives by quadrature."""
from time import perf_counter
import numpy as np
from scipy.special import logsumexp, roots_legendre
from fields import FinancialForces


class ContinuousRate:
    def __init__(self, *, top=.8, reset=.3, sigma=.4, order=96):
        if not (np.isfinite([top,reset,sigma]).all() and 0 < reset < top <= 4 and .1 <= sigma <= 2):
            raise ValueError("0 < reset < top <= 4 and .1 <= sigma <= 2 required")
        if isinstance(order,bool) or not isinstance(order,int) or not 16 <= order <= 512:
            raise ValueError("quadrature order must be an integer in [16,512]")
        started=perf_counter()
        self.top,self.reset,self.sigma,self.D=top,reset,sigma,sigma*sigma/2
        self.order=order
        self.forces=FinancialForces(top)
        nodes,weights=roots_legendre(order)
        self.nodes,self.weights=(nodes+1)/2,weights/2
        y=reset*self.nodes
        z=y[:,None]+(top-y[:,None])*self.nodes[None,:]
        fy=self.forces.integrated_features(y)
        fz=self.forces.integrated_features(z)
        self.basis=((fz-fy[:,None,:])/self.D).reshape(-1,3)
        weight=reset*self.weights[:,None]*(top-y[:,None])*self.weights[None,:]/self.D
        self.log_weights=np.log(weight).ravel()
        self.basis.setflags(write=False)
        self.log_weights.setflags(write=False)
        self.setup_seconds=perf_counter()-started

    def parameters(self,theta):
        theta=np.asarray(theta,dtype=float)
        if theta.shape!=(3,) or not np.isfinite(theta).all() or np.any(theta[1:] < 0) or np.max(abs(theta)) > 8:
            raise ValueError("finite (input, nonnegative Call force, nonnegative Put force), magnitude <= 8 required")
        return theta

    def evaluate(self,theta):
        theta=self.parameters(theta)
        exponent=self.log_weights+self.basis@theta
        log_time=float(logsumexp(exponent))
        if not -700 < log_time < 700:
            raise ArithmeticError("mean passage time outside explicit float64 output range")
        mass=np.exp(exponent-log_time)
        mean=mass@self.basis
        centered=self.basis-mean
        covariance=(centered.T*mass)@centered
        return dict(mean_time=float(np.exp(log_time)),rate=float(np.exp(-log_time)),
                    log_rate=-log_time,gradient_log_rate=-mean,hessian_log_rate=-covariance)

    def density(self,x,theta):
        theta=self.parameters(theta)
        x=np.asarray(x,dtype=float)
        self.forces._check(x)
        flat=x.ravel()
        limit=np.minimum(flat,self.reset)
        answer=np.zeros_like(flat)
        active=limit > 0
        u=limit[active,None]*self.nodes[None,:]
        psi_u=(self.forces.integrated_features(u)@theta)/self.D
        log_integral=logsumexp(-psi_u+np.log(self.weights)[None,:],axis=1)+np.log(limit[active])
        psi_x=(self.forces.integrated_features(flat[active])@theta)/self.D
        answer[active]=np.exp(self.evaluate(theta)["log_rate"]-np.log(self.D)+psi_x+log_integral)
        return answer.reshape(x.shape)
