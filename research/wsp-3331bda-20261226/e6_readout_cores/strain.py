"""Minimize exact squared excesses for one assignment, retaining a radial penalty."""
from access import *

def strain(B,ids,x0,it=260,beta=1.):
    A,b,H,z,c,term=concat(B,ids)
    x0=x0.copy()
    target=b+1.8*GAP
    def value(x,full=False):
        d=np.tanh(.5*(z+H@x[147:]))
        excess=np.maximum(0.,target-A@x[:147]-c*d)
        length=np.linalg.norm(x)
        overflow=max(0.,length-(R-1.e-6))
        v=.5*(excess@excess+beta*overflow*overflow)
        gradient=np.r_[-excess@A,-(excess*c*.5*(1-d*d))@H]
        if overflow>0:
            gradient+=(beta*overflow/length)*x
        if full:
            return v,excess,length
        return v,gradient
    r=minimize(value,x0,jac=True,method='L-BFGS-B',
          options=dict(maxiter=it,maxcor=20,maxls=60,ftol=1.e-16,gtol=1.e-11))
    x=r.x
    v,e,n=value(x,True)
    task_losses=np.add.reduceat(e*e,np.r_[0,np.cumsum([len(B[i][0]) for i in ids])[:-1]])
    return x,v,task_losses,n

def init(B):
    X=[rawdelta(row) for row in read('partial.json')['bank']]
    d=dist(B,X)
    assert np.array_equal(np.flatnonzero(d.min(axis=0)>=0.),[35])
    return X,d

def survey(tasks):
    B=[system4(t) for t in tasks]
    X,d=init(B)
    for i,x in enumerate(X):
        g=np.flatnonzero((d[i]<0.)&((d<0).sum(axis=0)==1)).tolist()+[35]
        st=clock()
        y,v,ls,n=strain(B,g,x,1000)
        ix=np.argsort(-ls)
        print('group',i,len(g),v,n,'top',[(g[j],round(float(ls[j]**.5),6),
             round(float(np.delete(d[:,g[j]],i).min()),6)) for j in ix[:10]],(clock()-st)/1.e9,flush=True)
if __name__=='__main__':
    survey(data()[0])
