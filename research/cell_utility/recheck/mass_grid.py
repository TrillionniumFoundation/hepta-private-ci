"""Equal number of development configurations. Never score a held-out row here."""
from itertools import product
import sys
from .mass_inputs import code,need,data,admit,N,digest
from .mass_baselines import adam,predict
from .mass_score import decision
import numpy as np


def candidate(x,y,width,rate,steps):
    random = np.random.default_rng(9300)
    d = x.shape[1]
    pars = [random.standard_normal((d,width))/np.sqrt(d),
            random.standard_normal((width,60))/np.sqrt(width),np.zeros(60)]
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
            pars[i] -= rate*a/(np.sqrt(q)+1.e-8)
    return pars


def select_bp(root):
    x,y,lang,owner,flags,_ = data(root)
    idx,truth = admit(y,lang,flags)
    z = x[idx]
    locked = predict(adam(z,truth),x,"bp",owner)
    grid = []
    for width,rate,steps in product((16,32,64),(.005,.01,.02,.04,.08),(10,20,40,80,160,320)):
        m = candidate(z,truth,width,rate,steps)
        pred = predict(m,x,"bp",owner)
        if (width,rate,steps)==(32,.02,80):
            need(np.array_equal(pred,locked),"reproduction")
        ok = (pred==y)[N:]
        grid.append([[width,rate,steps],int(ok.sum()),[int(ok[lang[N:]==j].sum()) for j in range(4)],
                     decision(pred[N:])])
    pick = max(range(len(grid)),key=lambda i:grid[i][1])
    return dict(grid=grid,index=pick,choice=grid[pick],features=digest(x.tolist()),
                accepted_rows=digest([idx.tolist(),truth.tolist()]))


if __name__=="__main__":
    print(code(select_bp(sys.argv[1])))
