"""Sixteen explicit latent experts. All rows in one batch are independent tasks."""
import numpy as np
Q=1<<24
K=16
HEADS=tuple((p,tail,h) for p in (.60,.70,.80,.90) for tail,h in ((0,0),(8,0),(0,.10),(0,.30)))
def check(x,msg='series'):
    if not x:raise ValueError(msg)
def validate(x):
    check(x.dtype==np.int8 and x.ndim==2 and x.shape[1]==128 and np.isin(x,(-1,1)).all(),'observations')

def single(x,p,tail,h):
    valid=0<p<1 and 0<=tail<128 and 0<=h<1 and not tail*h
    check(valid)
    if h==0:
        plus=(x>0).sum(axis=1)
        if tail:plus=128-plus-tail+2*(x[:,-tail:]>0).sum(axis=1)
        a=.5*np.power(p,plus)*np.power(1-p,128-plus)
        b=.5*np.power(1-p,plus)*np.power(p,128-plus)
    else:
        a=b=np.full(len(x),.5)
        for t in x.T:
            pos=t>0
            a,b=((1-h)*a+h*b)*np.where(pos,p,1-p),((1-h)*b+h*a)*np.where(pos,1-p,p)
    return a,b

def bank(x):
    validate(x)
    a,b=np.stack([single(x,*params) for params in HEADS],axis=-1)
    check(a.shape==b.shape==(len(x),16) and (a>0).all() and (b>0).all())
    return np.log(a+b),(a-b)/(a+b)

def apportion(mass,share=True):
    check(mass.ndim==2 and mass.shape[1]==K and np.isfinite(mass).all() and (mass>=0).all())
    total=mass.sum(1,keepdims=True)
    check((total>0).all())
    free=Q*31//32 if share else Q
    w=mass/total*free
    whole=np.floor(w).astype('<u4')
    remain=free-whole.sum(1,dtype=np.int64)
    check((remain>=0).all() and (remain<=K).all())
    indices=np.argsort(whole-w,axis=1,kind='stable')
    rows=np.arange(len(w))[:,None]
    whole[rows,indices]+=np.arange(K)<remain[:,None]
    whole+=np.uint32((Q-free)//K)
    check((whole.sum(1)==Q).all())
    return whole

def means(mass,m):
    return (mass*m).sum(1)/mass.sum(1)
def run(lm,m,hcsn,ewma):
    n,t,k=lm.shape
    check(k==K and m.shape==lm.shape and hcsn.shape==ewma.shape==(n,t))
    check(np.isfinite(lm).all() and (abs(m)<=1).all())
    release=np.empty((n,t+1,k),'<u4')
    release[:,0]=Q//K
    flat=np.full((n,k),Q//K,'<u4')
    fixed=flat.copy()
    votes={z:np.empty((n,t),'i1') for z in ['primary','bare','ewma','cold','no_share','skip','pst4','ewma_only','cold_bare']}
    abstain=np.empty((n,t),bool)
    pred=np.empty((n,t),'<f8')
    losses={z:np.zeros(n) for z in ['primary','cold','no_share','exact']}
    exact=np.full((n,k),1/K)
    for j in range(t):
        l=lm[:,j]
        b=m[:,j]
        peak=l.max(1)
        scale=np.exp(l-peak[:,None])
        current=release[:,j]*scale
        alt=fixed*scale
        f=exact*scale
        v=pred[:,j]=means(current,b)
        abstain[:,j]=np.abs(v)<.125
        h=hcsn[:,j];e=ewma[:,j]
        def revert(u):return np.where(abs(u)<.125,h,u)
        c=means(scale,b)
        read={'primary':revert(v),'bare':v,'ewma':np.where(abstain[:,j],e,v),
              'cold':revert(c),'no_share':revert(means(alt,b)),
              'skip':revert(means(release[:,j],b)),'pst4':h,'ewma_only':e,'cold_bare':c}
        for name,z in read.items():votes[name][:,j]=np.where(z>0,1,-1)
        for name,w in [('primary',current/Q),('cold',scale/K),('no_share',alt/Q),('exact',f)]:
            losses[name]-=peak+np.log(w.sum(1))
        release[:,j+1]=apportion(current)
        fixed=apportion(alt,False)
        exact=(31/32)*f/f.sum(1)[:,None]+1/512
    return dict(weights=release,fall=abstain,pred=pred,**votes,**{'loss_'+k:v for k,v in losses.items()})
