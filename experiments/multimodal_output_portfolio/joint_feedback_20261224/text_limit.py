"""Eliminate each late text coordinate exactly, then solve a piecewise quadratic."""
import numpy as np
from resource_opt import require


def block(q):
    # q[j] is weighted and stores the loss in (a, b_j, 1) coordinates.
    cuts=[0.,1.]
    slopes=[]
    for m in q:
        if m[1,1]<=1.e-24:
            require(abs(m[1]).max()<1.e-12,'zero direction')
            slopes.append((0.,0.))
            continue
        v,r=-m[0,1]/m[1,1],-m[1,2]/m[1,1]
        slopes.append((v,r))
        if v!=0.:
            cuts.append(-r/v)
        if v!=-1.:
            cuts.append((1-r)/(1+v))
    cuts=sorted(set(x for x in cuts if 0.<=x<=1.))
    options=cuts.copy()
    for left,right in zip(cuts,cuts[1:]):
        x=(left+right)/2.
        square=linear=0.
        for m,(v,r) in zip(q,slopes,strict=True):
            if v*x+r<=0:
                v,r=0.,0.
            if v*x+r>=1-x:
                v,r=-1.,1.
            d=np.array([1.,v,0.])
            c=np.array([0.,r,1.])
            square+=d@m@d
            linear+=d@m@c
        if square>0:
            options.append(np.clip(-linear/square,left,right))

    def point(x):
        late=np.array([np.clip(v*x+r,0.,1.-x) for v,r in slopes])
        z=np.array([[x,b,1.] for b in late])
        return float(np.einsum('ij,ijk,ik->',z,q,z)),float(x),late
    return min(map(point,options),key=lambda t:t[0])


def solve(task):
    require(task.s==0.,'original accounting')
    x=task.anchor.copy()
    ids=np.argmax(task.map[:,0,1,:],axis=1)//4-task.na
    means=[np.einsum('i,ijk->jk',task.w*(ids==j),task.q[:,0]) for j in range(task.nb)]
    mapping=task.map[:,0]
    h=np.einsum('n,nij,nik,njl->kl',task.w,task.q[:,0,:2,:2],mapping,mapping)
    positions=np.arange(0,task.size,4)
    eig=np.linalg.eigvalsh(h[np.ix_(positions,positions)])
    def members(i):
        return [k for k in range(task.nb) if task.na==1 or k//2==i]
    direct=0.
    for i in range(task.na):
        idx=members(i)
        value,a,b=block(np.array([means[k] for k in idx]))
        x[i*4]=a
        x[(task.na+np.array(idx))*4]=b
        direct+=value
    # Supremum of the tangent over each text polytope. Each vertex uses
    # either the early expert alone or an arbitrary subset of the late experts.
    quality,g=task.quality(x)
    row=task.w@g[:,0]
    support=0.
    for i in range(task.na):
        support+=max(row[i*4],sum(max(0.,row[4*(task.na+j)]) for j in members(i)))
    residual=support-row@x
    require(abs(1.-direct-task.w@quality[:,0])<1.e-12 and residual>=-1.e-12,'envelope')
    gain=(1.-direct-task.ref[0])/task.scale[0]
    return positions,x[positions],dict(rank=int((eig>1.e-11).sum()),dim=len(eig),
        smallest=float(eig[0]),value=float(gain),gap=float(max(0.,residual)/task.scale[0]))
