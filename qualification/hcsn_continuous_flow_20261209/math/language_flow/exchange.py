"""Exact line-search vertex exchanges for a five-component mixture."""
import numpy as np
import json,sys
from pathlib import Path
from refine import contexts,mixture,metric,mixscores,BASE
from scipy.optimize import brentq
def exchange(z,n=1):
    p=np.full(5,.2)
    logs=[]
    for iteration in range(4000):
        y=z@p
        assert min(y)>0
        g=(1/y)@z/len(z)
        gap=float((g.max()-p@g)/n)
        logs.append([iteration,float(np.mean(np.log(y))),gap])
        if gap<1e-10:break
        i=int(np.argmax(g));j=int(np.argmin(np.where(p>0,g,np.inf)))
        d=z[:,i]-z[:,j]
        q=p.copy();q[i]=q[j]=0.
        baseline=z@q
        v=p[i]+p[j]
        def obj(w):
            yy=baseline+w*z[:,i]+(v-w)*z[:,j]
            return np.mean(d/np.maximum(yy,1e-290))
        c=v if obj(v)>=0 else brentq(obj,p[i],v,xtol=1e-24,rtol=2e-15)
        p[i]=c
        p[j]=v-c
    assert gap<1e-8 and abs(p.sum()-1)<1e-12 and min(p)>=0
    assert min(np.diff(np.array(logs)[:,1]),default=0)>-1e-11
    return dict(p=p.tolist(),gap=gap,n=iteration,first=logs[0],last=logs[-1])
if __name__=='__main__':
    data,meta=contexts(Path(sys.argv[1]))
    z,w=mixture(data['cal'][0],True)
    result=exchange(z,64)
    for k,(e,g) in data.items():
        result[k]=metric(mixscores(e,np.array(result['p']),True))
    print(result['gap'],result['p'],result['test']['bits'])
    with Path(sys.argv[2]).open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
