"""One-shot fixed-feature readout and matched backpropagation controls."""
from source import *
from labels import reflect
from scipy.special import softmax
SEED=104729;RIDGE=.03
CONFIG={n:dict()for n in ['direct_full','linear','constant','kernel','no_mirror','no_barrier','no_trend','no_belief','no_liquidity',
                           'adam_head','bp_104729','bp_17','bp_71']}
CONFIG['linear']=dict(method='linear');CONFIG['constant']=dict(method='constant');CONFIG['kernel']=dict(method='kernel')
CONFIG['no_mirror']=dict(mirror=False)
for f in ('barrier','trend','belief','liquidity'):CONFIG['no_'+f]=dict(drop=f)
CONFIG['adam_head']=dict(method='head')
for n in (104729,17,71):CONFIG['bp_'+str(n)]=dict(method='bp',seed=n)
CONTROL=['no_gate','no_cost','immediate','nominal','wait']
def project(p):
    # Euclidean projection onto the probability simplex.
    v=np.sort(p,axis=1)[:,::-1];t=(v.cumsum(1)-1)/np.arange(1,p.shape[1]+1)
    k=(v>t).sum(1)-1;z=np.maximum(p-t[np.arange(len(p)),k,None],0)
    assert np.allclose(z.sum(1),1.)
    return z
def calibrated(name,z):
    if name=='outcome':return np.c_[project(z[:,:7]),project(z[:,7:10]),np.clip(z[:,10],0,1)]
    if name=='liquidity':return np.c_[np.clip(z[:,0],0,1),project(z[:,1:].reshape(-1,4)).reshape(len(z),-1)]
    if name=='trend':return project(z)
    z=np.clip(z,-1,1);z[:,:3]=0;return z
def features(X,P,b):
    if not P.shape[1]:return X
    return np.c_[X,np.tanh(X@P+b)/np.sqrt(P.shape[1])]
def gradients(X,Y,P,b,W,base,trainable):
    n=len(X);H=features(X,P,b);mu=H.mean(0);H-=mu
    err=H@W-Y
    loss=np.sum(err**2)/n+RIDGE*np.sum(W**2)
    dW=2*(H.T@err/n+RIDGE*W)
    if not trainable:return loss,[dW]
    A,t=base
    old=P-A;bias=b-t;loss+=.0003*(np.sum(old**2)+np.sum(bias**2))
    hidden=np.tanh(X@P+b)
    dh=(2./n)*(err-err.mean(0))@W[X.shape[1]:].T/np.sqrt(P.shape[1])
    dz=dh*(1-hidden*hidden)
    return loss,[dW,X.T@dz+.0006*old,dz.sum(0)+.0006*bias]
def fit(X,Y,method,seed):
    r=np.random.default_rng(seed)
    m=32 if method not in ('linear','constant','kernel')else 0
    P=r.normal(size=(X.shape[1],m));b=r.normal(scale=.25,size=m)
    rec=B(P=P,b=b,method=method,shift=Y.mean(0),steps=0,check=0.)
    if method=='constant':return rec
    if method=='kernel':
        rec.X=X.copy();rec.Y=Y.copy();return rec
    H=features(X,P,b);mu=H.mean(0);H-=mu;Z=Y-rec.shift
    if method in ('direct','linear'):
        W=np.linalg.solve(H.T@H+RIDGE*len(X)*np.eye(H.shape[1]),H.T@Z)
        rec.steps=1;rec.loss,grad=gradients(X,Z,P,b,W,(P,b),False)
        rec.check=abs(grad[0]).max();assert rec.check<1.e-9
    else:
        assert method in ('head','bp')
        trainable=method=='bp';W=np.zeros((H.shape[1],Y.shape[1]))
        origin=(P.copy(),b.copy());params=[W,P,b]if trainable else [W]
        first=[np.zeros_like(v)for v in params];second=[v.copy()for v in first]
        for step in range(1,641):
            loss,grad=gradients(X,Z,P,b,W,origin,trainable)
            if step in (9,151):
                directions=[r.normal(size=v.shape)/np.sqrt(v.size)for v in params]
                def check(h):
                    p=[v+h*u for v,u in zip(params,directions)]
                    A,t=(p[1],p[2])if trainable else(P,b)
                    return gradients(X,Z,A,t,p[0],origin,trainable)[0]
                discrepancy=abs((check(1.e-5)-check(-1.e-5))/2.e-5-sum(np.sum(v*u)for v,u in zip(grad,directions)))
                rec.check=max(rec.check,discrepancy);assert discrepancy<1.e-6
            for i,(v,g)in enumerate(zip(params,grad)):
                first[i]=.9*first[i]+.1*g;second[i]=.999*second[i]+.001*g*g
                eta=(.014 if i==0 else .006)*(.2 if step>480 else 1)
                v-=eta*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1.e-8)
        rec.steps=step;rec.loss=gradients(X,Z,P,b,W,origin,trainable)[0]
    rec.W=W;rec.mu=features(X,P,b).mean(0)
    return rec
def infer(m,X):
    if m.method=='constant':return np.tile(m.shift,(len(X),1))
    if m.method=='kernel':
        dist=np.maximum(0,(X*X).sum(1)[:,None]+(m.X*m.X).sum(1)-2*X@m.X.T)
        return softmax(-dist/.45,axis=1)@m.Y
    return (features(X,m.P,m.b)-m.mu)@m.W+m.shift
def inputs(x,drop,mirror,normal=None):
    u,v=design(x,drop)
    if normal is None:
        z=np.vstack([u,v])if mirror else u
        normal=z.mean(0),np.maximum(z.std(0),1.e-3)
    mu,s=normal
    return tuple(((a-mu)/s).clip(-4,4)/np.sqrt(a.shape[1])for a in (u,v)),normal
def fitting(x,y,drop='',method='direct',seed=SEED,mirror=True):
    assert x.k=='B'
    (u,v),normal=inputs(x,drop,mirror);heads={}
    for n,Y in y.data.items():
        sel=y.use[n];a=u[sel];b=Y
        if mirror:a=np.r_[a,v[sel]];b=np.r_[b,reflect(n,Y)]
        assert len(a)==len(b)and len(a)>0
        heads[n]=fit(a,b,method,seed)
    return B(heads=heads,normal=normal,drop=drop,mirror=mirror)
def predict(model,x):
    (u,v),_=inputs(x,model.drop,model.mirror,model.normal);output={}
    for n,m in model.heads.items():
        use=x.j==int(n[-1])if n.startswith('q')else np.ones(x.n,bool)
        left=infer(m,u[use])
        if model.mirror:left=(left+reflect(n,infer(m,v[use])))/2
        output[n]=calibrated(n,left)
    return output
def decision(x,p,limit,arm='direct_full'):
    tab=np.zeros((x.n,2),'i1')
    if arm=='wait':return tab
    for j in range(4):
        ids=np.flatnonzero(x.j==j);patterns_j=patterns(j)
        valid=(p['liquidity'][ids,0]>=.90)if arm!='no_gate'else np.ones(len(ids),bool)
        if arm!='no_cost':valid&=x.cost[ids]<=limit
        z=p['q'+str(j)].reshape(len(ids),len(patterns_j),3)*4.
        u=z.min(2)if arm!='nominal'else z[:,:,1]
        for r in (1,2):
            legal=abs(patterns_j).sum(1)<=r
            if arm=='immediate':legal&=~(patterns_j[:,1:]!=0).any(1)
            w=np.column_stack([u[:,legal&(patterns_j[:,0]==a)].max(1)for a in (0,1,-1)])
            trigger=valid&(w[:,1:].max(1)>w[:,0]+.05)
            tab[ids,r-1]=np.where(trigger,np.where(w[:,1]>=w[:,2],1,-1),0)
    return tab
def execute(x,tab):
    actions=np.zeros(len(x.t),'i1');r=np.full(x.hr,2)
    for i,h in enumerate(x.ix):
        k=h//4
        if r[k]>0:actions[h]=tab[i,r[k]-1];r[k]-=abs(actions[h])
    assert r.min()>=0
    return actions
