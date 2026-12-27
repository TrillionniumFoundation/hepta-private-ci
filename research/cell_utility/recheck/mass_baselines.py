"""Fresh NumPy baselines. Match the reference decisions without calling its fits."""
import numpy as np
from .mass_direct import best


def adam(x,y,steps=80):
    random = np.random.default_rng(9300)
    d = x.shape[1]
    pars = [random.standard_normal((d,32))/np.sqrt(d),
            random.standard_normal((32,60))/np.sqrt(32),np.zeros(60)]
    first = [0.,0.,0.]
    second = [0.,0.,0.]
    for it in range(1,steps+1):
        u,w,b = pars
        h = np.tanh(x@u)
        p = h@w+b
        p = np.exp(p-p.max(1,keepdims=True))
        p /= p.sum(1,keepdims=True)
        p[np.arange(len(p)),y] -= 1.
        p /= len(p)
        grads = x.T@((p@w.T)*(1.-h*h)),h.T@p,p.sum(0)
        for i,g in enumerate(grads):
            first[i] = first[i]*.9+g*.1
            second[i] = second[i]*.999+.001*g*g
            a = first[i]/(1.-.9**it)
            q = second[i]/(1.-.999**it)
            pars[i] -= .02*a/(np.sqrt(q)+1.e-8)
    return pars


def train(z,y,method,owner):
    if method=="bp":
        return adam(z,y)
    if method not in ("ridge","separate"):
        raise ValueError("method")
    b = np.eye(60)[y]
    if method=="separate":
        b = np.column_stack((b,np.eye(18)[owner[y]]))
    return np.linalg.solve(z.T@z+4*np.eye(z.shape[1]),z.T@b)


def predict(model,x,method,owner):
    if method=="bp":
        a,b,c = model
        return best(np.tanh(x@a)@b+c)
    z = x@model
    if method=="ridge":
        return best(z)
    service = best(z[:,60:])
    return best(np.where(service[:,None]==owner,z[:,:60],-1.e100))
