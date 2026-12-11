"""Independent FP32 inference of the existing recurrence; no output-only casts."""

import numpy as np

from model import CELLS, DELAY, DT, Network, reference

F32 = np.float32


def require32(**arrays):
    for name,value in arrays.items():
        if np.asarray(value).dtype != np.float32:
            raise TypeError(name+" promoted outside float32")


def bernoulli32(z):
    result = np.empty_like(z)
    small = abs(z) < F32(1e-3)
    x = z[small]
    result[small] = F32(1)-x/F32(2)+x*x/F32(12)-x**4/F32(720)+x**6/F32(30240)
    result[~small] = z[~small]/np.expm1(z[~small])
    require32(bernoulli=result)
    return result


def solve32(up,down,rhs):
    dt = F32(DT)
    diagonal = F32(1)+dt*(up+down)
    lower,upper = -dt*up[...,:-1],-dt*down[...,1:]
    value = rhs.copy()
    require32(diagonal=diagonal,lower=lower,upper=upper,rhs=value)
    for k in range(1,rhs.shape[-1]):
        factor = lower[...,k-1]/diagonal[...,k-1]
        diagonal[...,k] -= factor*upper[...,k-1]
        value[...,k] -= factor*value[...,k-1]
    value[...,-1] /= diagonal[...,-1]
    for k in range(rhs.shape[-1]-2,-1,-1):
        value[...,k] = (value[...,k]-upper[...,k]*value[...,k+1])/diagonal[...,k]
    require32(solve=value)
    return value


class Network32(Network):
    """Serialize fixed tables once; execute the whole recurrence in FP32."""

    def __init__(self,arm):
        super().__init__(arm)
        self.geo = {k:np.asarray(v,dtype=np.float32) for k,v in self.geo.items()}
        self.features = self.features.astype(np.float32)
        self.scale = self.scale.astype(np.float32)
        if arm == "tanh_state_matched":
            self.alpha,self.threshold,self.gain = (v.astype(np.float32)
                for v in (self.alpha,self.threshold,self.gain))
        require32(features=self.features,**self.geo)

    def initial(self,batch):
        state = np.zeros((batch,CELLS,self.state_size),dtype=np.float32)
        if self.arm != "tanh_state_matched":
            state[...,:self.state_size-DELAY] = self.geo["reset"]
        return state

    def rate32(self,u):
        diffusion,top = F32(reference.DIFFUSION),F32(reference.TOP)
        dx = self.geo["dx"]
        pe = (F32(reference.REFERENCE)-diffusion/top*u[...,None]-self.geo["force"])*dx/diffusion
        scale = diffusion/(dx*dx)
        up,down = scale*bernoulli32(-pe),scale*bernoulli32(pe)
        up[...,-1] = F32(0)
        require32(pe=pe,up=up,down=down)
        return up,down

    def step32(self,state,u):
        if self.arm == "tanh_state_matched":
            proposal = np.tanh(u[...,None]/F32(10)*self.gain+self.threshold+F32(.5)*state)
            result = (F32(1)-self.alpha)*state+self.alpha*proposal
        else:
            grid = self.state_size-DELAY
            p,age = state[...,:grid],state[...,grid:]
            up,down = self.rate32(u)
            v = solve32(up,down,p)
            event = F32(DT)*down[...,0]*v[...,0]
            result = np.concatenate([v+self.geo["reset"]*age[...,0,None],
                                     age[...,1:],event[...,None]],axis=-1)
        require32(state=result)
        return result

    def forward(self,params,x):
        require32(observations=x,**params)
        state = self.initial(len(x))
        mass_error,minimum = 0.,0.
        for t in range(x.shape[1]):
            y = (state@self.features).reshape(len(x),-1)
            raw = x[:,t]@params["input"].T+params["bias"]+y@params["recurrent"].T
            u = F32(30)*np.tanh(raw/F32(30))
            require32(raw=raw,drive=u,recurrent_features=y)
            state = self.step32(state,u)
            if self.arm != "tanh_state_matched":
                mass_error = max(mass_error,float(np.max(abs(state.sum(-1)-F32(1)))))
                minimum = min(minimum,float(state.min()))
        features = (state@self.features).reshape(len(x),-1)
        prediction = features@params["readout"]+params["offset"][0]
        require32(final_state=state,features=features,prediction=prediction)
        return {"features":features,"prediction":prediction,"final_state":state,
                "mass_error":mass_error,"minimum_state":minimum,
                "dtype":{"state":str(state.dtype),"features":str(features.dtype),"prediction":str(prediction.dtype)}}

