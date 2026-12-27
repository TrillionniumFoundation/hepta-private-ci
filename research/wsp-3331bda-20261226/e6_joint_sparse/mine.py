"""Generate local two-layer alternatives and a fractional LP menu using function values."""
from problem import *
import warnings
M0=3.10e-5
FEAT=np.array([0,1,2,3,4,7,8,*range(76,86)])

def donors(c,Y,l):
    states=np.flatnonzero(np.any(Y!=0,axis=1))
    X=c.features[states][:,FEAT]
    Z=c.pre[states].T
    H=c.hidden[states].T
    W=O[:,:48].T
    Y=Y[states]
    k=8
    seeds=np.stack([np.zeros(len(FEAT)),*[(c.features[9]-c.features[16])[FEAT]*s for s in (-1.,1.)]])
    mask=np.array([[0.,0.,0.,0.],[0,0,0,1],[0,0,1,0],[0,0,1,1]])[:,None,None,:]
    u=np.broadcast_to(seeds[:,None,None,None,:],(3,4,k,48,len(FEAT)))
    for it in range(24):
        h=np.tanh(Z+u@X.T)
        v=h@Y
        d=v*mask
        d[...,:2]=np.where(v[...,:2]**2>l,v[...,:2],0)
        pre=Z+u@X.T
        chord=(np.tanh(pre+1/256)-np.tanh(pre-1/256))*128
        g=((W+d)@Y.T*chord)@X
        delta=.6*u+.4*g
        if it<19:
            top=np.sort(abs(delta),axis=-1)[...,::-1]
            pivot=np.stack([top[:,:,j,:,j]for j in range(k)],2)
            active=abs(delta)>=pivot[...,None]
        u=delta*active
        u=u/np.maximum(1.,np.linalg.norm(u,axis=-1,keepdims=True)/R)
    uu=np.concatenate([u.reshape(-1,48,len(FEAT)),np.zeros((1,48,len(FEAT)))])
    h=np.tanh(Z+uu@X.T)
    v=h@Y
    d=np.where(v*v>=l,v,0.)
    score=(2*(((h-H[:48])@Y)*W+v*d).sum(-1)-(d*d).sum(-1)-(uu*uu).sum(-1)-
           l*(np.count_nonzero(d,axis=-1)+np.count_nonzero(uu,axis=-1)))
    best=np.argmax(score,axis=0)
    result=[]
    for i,j in enumerate(best):
        a=np.zeros(86);a[FEAT]=uu[j,i]
        result.append((i,a,d[j,i]))
    q=Y.sum(0)
    result.append((48,np.zeros(86),np.where(q*q>=l,q,0.)))
    return result

def run(key,iters=44):
    c=initial(key)[0]
    rec=json.loads((ROOT/'upper.json').read_bytes())['results'][key]
    x=decode(rec['patch']).astype(float)
    U=x[196:].reshape(48,86)
    D=x[:196].reshape(4,49).T
    def delta(i,u,d):
        h=np.tanh(c.pre[:,i]+c.features@u)if i<48 else np.ones(len(c.features))
        return (h-c.hidden[:,i])[:,None]*O[:,i]+h[:,None]*d
    cache={}
    def add(i,u,d):
        v=np.r_[u,d]
        k=np.count_nonzero(v)
        if k==0:return
        cache[i,v.tobytes()]=(i,u,d,k,v@v,delta(i,u,d))
    for i in range(49):
        u=U[i]if i<48 else np.zeros(86);d=D[i]
        for factor in (1.,.98,1.02):add(i,u*factor,d*factor)
        for a in np.flatnonzero(u):
            y=u.copy();y[a]=0.;add(i,y,d)
        for a in np.flatnonzero(d):
            y=d.copy();y[a]=0.;add(i,u,y)
    z=forward(c,x)[1]
    best=None
    track=[]
    for it in range(iters):
        idx,u,d,k,w,deltaq=map(np.asarray,zip(*cache.values()))
        G=c.competition.copy()
        y0=z[c.index,3].copy()
        G[:,3]*=128*(np.tanh((y0+1/256)/2)-np.tanh((y0-1/256)/2))
        raw=z.copy();raw[:,3]=np.tanh(raw[:,3]/2)
        lhs=(c.competition*raw[c.index]).sum(1)
        offset=lhs+(G*(c.logits-z)[c.index]).sum(1)
        mat=np.eye(49)[idx].T
        columns=(deltaq[:,c.index]*G).sum(-1).T
        constraints=np.vstack([mat,w[None],-columns])
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            lp=linprog(k,A_ub=constraints,b_ub=np.r_[np.ones(49),R**2-1.e-6,offset-M0],
                  method='highs',options={'threads':1})
        assert lp.success
        z=c.logits+np.einsum('j,jta->ta',lp.x,deltaq)
        raw=z.copy();raw[:,3]=np.tanh(raw[:,3]/2)
        gap=(c.competition*raw[c.index]).sum(1).min()
        if gap>LIMIT and (best is None or lp.fun<best[0]):
            mix=[(int(idx[j]),float(lp.x[j]),u[j],d[j])for j in np.where(lp.x>1.e-10)[0]]
            best=lp.fun,mix,z
        v=-lp.ineqlin.marginals
        l=1/max(50,v[49]);m=v[50:]*l*.5
        Y=np.zeros_like(z)
        np.add.at(Y,c.index,G*m[:,None])
        track.append([it,len(k),float(lp.fun),float(gap)])
        for item in donors(c,Y,l):add(*item)
        if it>10 and best and best[0]<35.999:break
    E,mix,z=best
    code=[dict(i=i,p=int(a*(1<<40)),u=[[int(j),float(u[j])]for j in np.flatnonzero(u)],
               d=[[int(j),float(d[j])]for j in np.flatnonzero(d)])for i,a,u,d in mix]
    return dict(track=track,donors=code)

if __name__=='__main__':
    print(json.dumps(run('10'),indent=2,sort_keys=True))
