"""Visible-image geometry support and post-hoc feasibility witnesses.

The Cartesian support is generated before looking at targets. The search below
uses those targets and must never be used in an inference routine.
"""
from pose import (np,Path,sys,json,c,m,augment,local_mean,residual_bank,PARAM,poses,
                  scale,K)
from scipy.ndimage import affine_transform
from tail import F,T,Q,LEVEL,bounds,scales


def byte(x):
    return np.rint(255*x.clip(0,1))/255


def transform(image,size,y,x):
    # Pull back around the middle of the fixed ten by ten grid.
    grid=image.reshape(4,-1,10,10)
    bias=(1.-size)*4.5
    return affine_transform(grid,np.diag([1.,1.,size,size]),offset=[0.,0.,bias-y,bias-x],
                        order=1,prefilter=False,mode="nearest").reshape(image.shape)


def optics(value,control):
    size,y,x,contrast,brightness=control
    raw=transform(value,size,y,x)
    center=raw.mean(-1,keepdims=True)
    return center+contrast*(raw-center)+brightness if contrast!=1. else raw+brightness


def grid():
    for scale in (1.,.88,1.12):
        for y in (0.,-.7,.7,-1.4,1.4):
            for x in (0.,-.7,.7,-1.4,1.4):
                for contrast,light in [(1.,0.),(1.,-.04),(1.,.04),(.85,0.),(1.15,0.)]:
                    yield (scale,y,x,contrast,light)


def cartesian(mu,bank,frame):
    speech=byte(np.concatenate([mu[1][:,None],mu[1][:,None]+bank[1].transpose(1,0,2)],axis=1))
    di,dv=poses(frame)
    view=[]
    for z,h in zip((mu[2],mu[3]),(di,dv),strict=True):
        g=np.stack([optics(z,k) for k in grid()],axis=1)
        view.append(byte(np.concatenate([g,z[:,None]+h[None]],axis=1)))
    return speech,*view


def reduce_support(space,targets,w,keep):
    """Restrict the search using target information for an existence upper bound only."""
    _,image,video=space
    ids=[]
    for j in range(4):
        chosen={0}
        costs=0.
        for z,k in ((image,2),(video,3)):
            source=z[j]
            obs=targets[k][:,j]
            diff=np.sum(source**2,axis=1)[None,:]+np.sum(obs**2,axis=1)[:,None]-2*obs@source.T
            costs+=diff/(w[k]*obs.shape[1])
        for row in costs:
            chosen.update(np.argsort(row)[:keep])
        ids.extend((j,int(k)) for k in sorted(chosen))
    labels,index=np.asarray(ids).T
    return labels,index


def oracle(z,labels):
    # All audio choices allow every visual atom in the same label.
    u=np.zeros_like(z)
    for j in range(4):
        start=np.flatnonzero(labels==j)
        rows=start[np.argmin(z[start],axis=0)]
        cost=z[rows,np.arange(K+1)]
        chosen=[k for k in 1+np.argsort(cost[1:])[:8] if cost[k]<cost[0]]
        for k in chosen:
            u[rows[k],k]=1./32
        u[rows[0],0]=.25-len(chosen)/32
    return u


def gram(x,y,w):
    dist=(np.sum(x*x,1)[:,None]+np.sum(y*y,1)[None,:]-2*x@y.T)
    return np.exp(-.25*np.maximum(0.,dist)/(w*x.shape[1]))


def blocks(space,targets,w,labels,index):
    speech,image,video=space
    n=len(targets[0])
    im=image[labels,index]
    vi=video[labels,index]
    s=speech.reshape(4*(K+1),-1)
    a=gram(s,s,w[1]).reshape(4,K+1,4,K+1)
    g=gram(im,im,w[2])*gram(vi,vi,w[3])*np.exp(-.25*(labels[:,None]!=labels[None,:]))
    obs=[q.reshape(n*4,-1) for q in targets]
    k0=np.ones((n,4,4))
    for j in range(4):
        k0*=np.exp(-.25*c.distance(targets[j],w[j],j))
    const=k0.mean((1,2))
    ids=np.tile(np.arange(4),n)
    vis=(gram(im,obs[2],w[2])*gram(vi,obs[3],w[3])*np.exp(-.25*(labels[:,None]!=ids[None,:])))
    acoustic=gram(s,obs[1],w[1]).reshape(4,K+1,n,4)
    prod=np.einsum('rnt,rknt->nrk',vis.reshape(len(im),n,4),acoustic[labels])/4
    def apply(p):
        result=np.zeros_like(p,dtype=float)
        for i in range(4):
            idx=np.where(labels==i)[0]
            for j in range(4):
                col=np.where(labels==j)[0]
                result[idx]+=g[np.ix_(idx,col)]@p[col]@a[i,:,j,:].T
        return result
    return apply,prod,const


def integer(x,labels):
    u=np.floor(x*T).astype(np.int64)
    for j in range(4):
        idx=np.flatnonzero(labels==j)
        u[idx[0],0]+=T//4-u[idx].sum()
        assert max(u[idx,1:].sum(0))<=T//32
    assert u.min()>=0 and u.sum()==T
    return u


def propose(problem,labels,maxsteps=300):
    apply,cross,const=problem
    x=oracle(-cross.mean(0),labels)
    kx=apply(x)
    best=float("inf")
    for step in range(maxsteps):
        h=const+(x*kx).sum()-2*np.einsum("rij,ij->r",cross,x)
        if h.max()<best:
            saved=x.copy()
            best=float(h.max())
            if best<float(LEVEL)-.002:break
        scale=max(.0002,.02/(1.+step/10))
        soft=np.exp((h-h.max())/scale)
        dy=kx-np.einsum('r,rij->ij',soft/soft.sum(),cross)
        v=oracle(dy,labels)
        kv=apply(v)
        progress=2./(step+3)
        x=x*(1.-progress)+v*progress
        kx=kx*(1.-progress)+kv*progress
    return integer(saved,labels),best


def selected(space,labels,index,u):
    speech,image,video=space
    r,k=np.where(u>0)
    ids=labels[r]
    pos=index[r]
    matrix=[np.eye(4)[ids],speech[ids,k],image[ids,pos],video[ids,pos]]
    return matrix,u[r,k]


def certify(mass,output,targets,sc):
    result=[]
    for truth in zip(*targets,strict=True):
        lo,hi=bounds(output,truth,sc)
        result.append(tuple(F(int(mass@h@mass),Q) for h in (lo,hi)))
    return result


def summarize(vals):
    return dict(total=len(vals),feasible=sum(v<=LEVEL for u,v in vals),
        maximum=[float(max(x[j] for x in vals)) for j in range(2)],
        mean=[float(sum(x[j] for x in vals)/len(vals)) for j in range(2)])


def experiment(bags):
    tr=bags[0]
    sc=scales(tr[2])
    w=scale(tr)
    bank=residual_bank(tr,PARAM)
    a=np.concatenate([s[0] for s in bags[2:]])
    x=np.concatenate([s[1] for s in bags[2:]])
    y=[np.concatenate(columns) for columns in zip(*(s[2] for s in bags[2:]),strict=True)]
    fr=np.concatenate([s[3][0] for s in bags[2:]])
    mu=local_mean(tr,x,PARAM)
    actors=[]
    requests=[]
    individuals=[]
    sizes=[]
    for person in np.unique(a):
        ids=np.flatnonzero(a==person)
        i=ids[0]
        assert np.all(x[ids,2:]==x[i,2:]) and np.all(fr[ids]==fr[i])
        space=cartesian([t[i] for t in mu],bank,fr[i])
        targets=[q[ids] for q in y]
        labels,index=reduce_support(space,targets,w,4)
        problem=blocks(space,targets,w,labels,index)
        p,loss=propose(problem,labels)
        output,mass=selected(space,labels,index,p)
        results=certify(mass,output,targets,sc)
        exact=problem[2]+(p*problem[0](p)).sum()/T**2-2*np.einsum("rij,ij->r",problem[1],p)/T
        assert all(float(lo)<=h<=float(hi) for h,(lo,hi) in zip(exact,results,strict=True))
        requests.extend(results)
        actors.append(tuple(max(row[j] for row in results) for j in (0,1)))
        sizes.append(len(mass))
        for ii,(lo,hi) in enumerate(results):
            if hi<=LEVEL:
                individuals.append((lo,hi))
            else:
                each=[q[ii:ii+1] for q in targets]
                point,value=propose((problem[0],problem[1][ii:ii+1],problem[2][ii:ii+1]),labels)
                o,u=selected(space,labels,index,point)
                individuals.extend(certify(u,o,each,sc))
    return dict(full=4*space[1].shape[1]*space[0].shape[1],
        actors=summarize(actors),shared=summarize(requests),specific=summarize(individuals),
        nonzeros=[min(sizes),max(sizes)])


if __name__=="__main__":
    print(json.dumps(experiment(augment(*map(Path,sys.argv[1:]))),allow_nan=False))
