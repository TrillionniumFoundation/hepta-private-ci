"""Local least squares on frozen hard events with full re-encoding after each write."""
import numpy as np
from sparse.channel import encode,restore,terms,DT,GAIN
from sparse.packet import D
from softgate.relax import dynamics

LINEAR=('leak','dpcm')
STEPS=6
FACTORS=(1.,.5,.25,.125)
DAMP=1.e-5


def starting(omega):
    # Exact priority for weighted one-step error, then restricted to the BP parameter box.
    z=np.log(omega)
    theta=np.clip(z-z.mean(),-.5,.5)
    return np.stack((theta,np.zeros(D),np.zeros(D)))


def capture(raw,k,mode,base,budget,par):
    theta,t,q=par
    mask,code,hist=encode(raw,mode,k*np.exp(q),base*np.exp(t+q),budget,np.exp(theta-2*q))
    return mask,code,(hist-raw[:,:1])*k


def replay(mode,base,budget,par,mask,code,tangent=False):
    """Forward tangent in relative width and log operating scale per channel."""
    _,t,q=par
    width=base*np.exp(t)
    d=restore(code,width,budget[1])
    s=np.zeros_like(d[:,0])
    x=s.copy();h=s.copy()
    r0=terms(s,mode,GAIN)[1] if mode!='dpcm' else 0.
    xs=[];J=[]
    sw=hw=xw=sq=hq=xq=0.
    for j in range(d.shape[1]):
        p,h,dyn=dynamics(s,h,q,mode,r0)
        m=mask[:,j]
        s=np.where(m,d[:,j],p)
        x=x+(s-p)/DT
        xs.append(x)
        if tangent:
            ps,ph,pq,hs,hh,hp=dyn
            pw=ps*sw+ph*hw
            p2=ps*sq+ph*hq+pq
            hw,hq=hs*sw+hh*hw,hs*sq+hh*hq+hp
            sw,sq=np.where(m,d[:,j],pw),np.where(m,0.,p2)
            xw=xw+(sw-pw)/DT
            xq=xq+(sq-p2)/DT
            J.append(np.stack([xw,xq],axis=-1))
    pred=np.stack(xs,axis=1)
    if not tangent:
        return pred
    jac=np.stack(J,axis=1)
    if mode in LINEAR:
        np.testing.assert_allclose(jac[:,:,:,0],pred,rtol=0.,atol=1e-11)
        assert not jac[:,:,:,1].any()
    return pred,jac


def solve(mode,par,J,residual):
    j=J.reshape(-1,D,2).transpose(1,0,2)
    r=residual.reshape(-1,D).T[:,:,None]
    n=j.shape[1]
    g=j.transpose(0,2,1)@j/n
    b=j.transpose(0,2,1)@r/n
    if mode in LINEAR:
        den=g[:,0,0]
        dw=np.divide(b[:,0,0],den,out=np.zeros_like(den),where=den>0.)
        dq=np.zeros(D)
    else:
        v=np.linalg.solve(g+DAMP*np.eye(2),b)
        dw,dq=v[:,:,0].T
    t,q=par[1:]
    dw=np.clip(dw,np.exp(-.5-t)-1.,np.exp(.5-t)-1.)
    dq=np.clip(dq,-.5-q,.5-q)
    return np.stack((dw,dq))


def move(par,step,scale):
    theta,t,q=par
    dw,dq=step
    trial=np.stack((theta,t+np.log1p(scale*dw),q+scale*dq))
    assert (abs(trial)<=.5000000001).all()
    return trial


def fit(raw,k,mode,base,budget,omega):
    par=starting(omega)
    X=k*(raw[:,1:]-raw[:,:1])
    def loss(z):
        return float(np.mean(omega*(z-X)**2))
    mask,code,pred=capture(raw,k,mode,base,budget,par)
    rows=[]
    current=loss(pred)
    count=1
    for j in range(STEPS):
        check,J=replay(mode,base,budget,par,mask,code,True)
        err=np.max(abs(pred-check))
        assert err<1e-10
        step=solve(mode,par,J,X-pred)
        full=move(par,step,1.)
        frozen=replay(mode,base,budget,full,mask,code)
        expected=pred+(J*step.T).sum(-1)
        if mode in LINEAR:
            np.testing.assert_allclose(frozen,expected,rtol=0.,atol=1e-10)
            assert loss(frozen)<=current+1e-12
        improved=False
        for scale in FACTORS:
            trial=move(par,step,scale)
            a,c,p=capture(raw,k,mode,base,budget,trial)
            count+=1
            after=loss(p)
            if scale==1.:
                candidate=after
            if after<current-1e-11:
                improved=True
                break
        rows.append(dict(iteration=j+1,before=current,linearized=loss(expected),
                         frozen=loss(frozen),reencoded=candidate,accepted=scale if improved else 0.,
                         after=after if improved else current,encodes=count,check=err))
        if not improved:
            break
        mask,code,pred,par,current=a,c,p,trial,after
    return par,rows
