"""Solve a regularized kernel readout on validated demonstrations only."""
from itertools import product
import sys
import numpy as np
from .mass_inputs import data,admit,digest,code,need,N,D


def configs():
    return product(("dot","unit",1,2,4,8),(.0625,.25,1,4,16),(0,.5,1))


def kernel(a,b,family):
    k = a@b.T
    if family=="dot":
        return k
    left = np.linalg.norm(a,axis=1)
    right = np.linalg.norm(b,axis=1)
    need(np.all(left>0) and np.all(right>0),"zero norm")
    u = k/left[:,None]/right
    if family=="unit":
        return u
    need(family in (1,2,4,8),"kernel")
    return np.exp(family*(u-1))


def targets(y,power):
    scale = np.maximum(1.,np.bincount(y,minlength=60))**(-power)
    return np.eye(60)[y]*scale


def fit(z,y,config):
    family,reg,power = config
    need(len(z)==len(y)>0 and reg>0,"input")
    gram = kernel(z,z,family)
    gram.flat[::len(z)+1] += reg
    return z,np.linalg.solve(gram,targets(y,power)),family


def values(model,x):
    z,w,family = model
    return kernel(x,z,family)@w


def best(s):
    need(np.isfinite(s).all(),"nonfinite")
    return (s-1.e-10*np.arange(s.shape[1])).argmax(axis=1)


def select(x,y,lang,flags):
    need(len(x)==len(y)==len(lang)==D and len(flags)==N,"development only")
    idx,truth = admit(y,lang,flags)
    table = []
    for config in configs():
        pred = best(values(fit(x[idx],truth,config),x[N:]))
        right = pred==y[N:]
        table.append([config,int(right.sum()),[int(right[lang[N:]==j].sum()) for j in range(4)],
                      digest(pred.tolist())])
    pick = max(range(len(table)),key=lambda i:table[i][1])
    return dict(accepted=len(idx),classes=len(set(truth)),choice=table[pick][:3],index=pick,
                features=digest(x.tolist()),accepted_rows=digest([idx.tolist(),truth.tolist()]),
                support=np.bincount(flags[:,1],minlength=8).tolist(),grid=table)


if __name__=="__main__":
    x,y,lang,_,flags,_ = data(sys.argv[1])
    print(code(select(x,y,lang,flags)))
