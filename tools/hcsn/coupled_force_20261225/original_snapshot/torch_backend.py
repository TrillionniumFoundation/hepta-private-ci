"""Ordinary Torch autodiff through the same source-dependent uniformization model."""
import numpy as np
import torch


class TorchCoupled:
    def __init__(self, model):
        self.model=model
        self.F=torch.tensor(model.F,dtype=torch.float64)
        self.match=torch.tensor(model.match,dtype=torch.int64)
        self.plans=[(chunks,torch.tensor(p,dtype=torch.float64)) for chunks,p in model.plans]
        self.reset=torch.nn.functional.one_hot(torch.tensor(model.grid.reset_index),model.grid.cells).to(torch.float64)
        self.top=torch.nn.functional.one_hot(torch.tensor(model.grid.cells-1),model.grid.cells).to(torch.float64)

    def operator(self, value, up, down, mark, stay):
        zeros=torch.zeros_like(value[:,:,:1])
        upper=torch.cat((zeros,value[:,:,:-1]*up[:,None,:-1]),dim=2)
        reflected=value[:,:,-1,None]*up[:,-1,None,None]*self.top
        lower=torch.cat((value[:,:,1:]*down[:,None,1:],zeros),dim=2)
        crossing=value[:,:,0].sum(dim=1)*down[:,0]
        symbols=torch.nn.functional.one_hot(mark,2).to(torch.float64)
        return value*stay[:,None,:]+upper+reflected+lower+crossing[:,None,None]*symbols[:,:,None]*self.reset

    def evaluate(self, weights):
        w=torch.tensor(np.asarray(weights),dtype=torch.float64,requires_grad=True)
        if w.shape != (self.model.dim,) or not bool(torch.all(torch.isfinite(w))) or bool(torch.any(w[-2:] < 0)):
            raise ValueError("finite matching force coefficients required")
        mu=self.F@w
        if bool(torch.any(torch.abs(mu)>self.model.grid.drift_limit*(1+2e-14))):
            raise ValueError("fixed drift limit exceeded")
        grid=self.model.grid
        diffusion=.5*grid.sigma**2
        z=mu*grid.spacing/diffusion
        def bernoulli(t):
            small=torch.abs(t)<=.05
            safe=torch.where(small,torch.ones_like(t),t)
            polynomial=1-t/2+t*t/12-t**4/720+t**6/30240-t**8/1209600
            return torch.where(small,polynomial,safe/torch.expm1(safe))
        up=diffusion/grid.spacing**2*bernoulli(-z)/grid.uniform_rate
        down=diffusion/grid.spacing**2*bernoulli(z)/grid.uniform_rate
        value=torch.nn.functional.one_hot(self.match[:,0],2).to(torch.float64)[:,:,None]*self.reset
        for j,(chunks,poisson) in enumerate(self.plans):
            if self.model.memory=="restart" and j:
                value=value.sum(dim=2,keepdim=True)*self.reset
            for _ in range(chunks):
                power=value
                value=poisson[:,0,None,None]*power
                for k in range(1,poisson.shape[1]):
                    power=self.operator(power,up[:,j],down[:,j],self.match[:,j+1],1-up[:,j]-down[:,j])
                    value=value+poisson[:,k,None,None]*power
        evidence=value[:,1,:].sum(dim=1)
        if not bool(torch.all(torch.isfinite(evidence) & (evidence>=1e-180))):
            raise ArithmeticError("Torch terminal evidence outside contract")
        loss=-torch.log(evidence).sum()+.5*self.model.lam*(w@w)
        loss.backward()
        result=float(loss.detach()),w.grad.detach().numpy().copy()
        if not np.isfinite(result[0]) or not np.isfinite(result[1]).all():
            raise ArithmeticError("non-finite Torch result")
        return result


def parity(model, lower, upper):
    rng=np.random.default_rng(2026122582)
    backend=TorchCoupled(model)
    rows=[]
    for point in [lower,upper]+[rng.uniform(lower,upper) for _ in range(6)]:
        a,g=model.objective_gradient(point)
        b,h=backend.evaluate(point)
        row=dict(value_error=abs(a-b),gradient_scaled_error=float(np.max(abs(g-h)/(1+abs(g)))))
        if row["value_error"]>2e-10 or row["gradient_scaled_error"]>2e-10:
            raise ArithmeticError(("actual Torch parity failed",row))
        rows.append(row)
    return rows
