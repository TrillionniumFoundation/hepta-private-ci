"""Full rank: every accepted movement spends a finite, per-row output risk allowance."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from drift_world import Q,R,S,need,logits
from decoder_hcsn import sigmoid
K=1<<18
M=784
L1=R//2
MAX_DEN=16
RMS_DEN=64
MSE_DEN=512


class Rejected(ValueError):pass


def check(ok,msg):
    if not ok:raise Rejected(msg)


def cross_direction(P,E,Te,W,mode='metric'):
    # Orthogonal output component of a centered edit-bank cross moment.
    X=E[:,:64]/Q
    X=X-X.mean(0)
    C=X.T@(Te-Te.mean(0))/len(E)
    H=P[:,:64]/Q
    mu=H.mean(0)
    G=(H-mu).T@(H-mu)/len(P)
    lam=np.trace(G)/64/4
    G+=lam*np.eye(64)
    B=np.column_stack([np.ones(M),Te.mean(0),W.T/R])
    U,d,_=np.linalg.svd(B,full_matrices=False)
    U=U[:,d>d[0]*1e-11]
    Cp=C-(C@U)@U.T
    if mode=='metric':A=np.linalg.solve(G,Cp)
    elif mode=='plain':A=Cp
    else:raise ValueError(mode)
    dot=float(np.sum(A*Cp))
    norm=float(np.sum(A*(G@A)))
    optimum=float(np.sqrt(np.sum(Cp*np.linalg.solve(G,Cp))))
    info=dict(lambda_=float(lam),subspace=U.shape[1],metric_efficiency=dot/(np.sqrt(norm)*optimum))
    return np.vstack([A,-mu@A]),info


def unit(P,E,Te,W,arm):
    if arm in ('metric','plain'):return cross_direction(P,E,Te,W,arm)
    if arm=='shrink':return -W/R,{}
    if arm=='contrast':return W/R,{}
    if arm=='template':
        A=np.zeros_like(W,dtype=float)
        A[-1]=Te.mean(0)-sigmoid(logits(E,W)).mean(0)
        return A,{}
    raise ValueError(arm)


def radius(P,Tp,E,W,A):
    z=logits(P,W)
    v=(P/Q)@A
    ze=logits(E,W)
    ve=(E/Q)@A
    def minratio(u,v):return float(np.min(u/np.maximum(np.abs(v),1e-30)))
    r=min(.5/np.max(np.sum(np.abs(A),axis=0)),
          minratio(2/3-np.abs(z),v),minratio(2/3-np.abs(ze),ve),
          4/MAX_DEN/np.max(np.abs(v)),
          4/RMS_DEN/np.sqrt(np.max(np.mean(v*v,axis=1))))
    check(r>0,'domain')
    # For every fraction of r the derivative stays within [m,1/4].
    m=.25-(np.abs(z)+r*np.abs(v))**2/16
    signed=(sigmoid(z)-Tp)*v
    a=2*np.mean(np.where(signed>0,.25,m)*signed,axis=1)
    b=np.mean(v*v,axis=1)/16
    # Positive root of a*t+b*t*t<=epsilon, even when a is negative.
    disc=np.sqrt(a*a+4*b/MSE_DEN)
    roots=np.where(a>=0,2/MSE_DEN/np.maximum(disc+a,1e-30),
                   (disc-a)/np.maximum(2*b,1e-30))
    return .875*min(r,float(roots.min()))


def propose(P,Tp,E,Te,W,arm):
    A,info=unit(P,E,Te,W,arm)
    r=radius(P,Tp,E,W,A)
    return np.rint(r*A*R).astype(np.int64),dict(scale=r,**info)


def exact_product(X,W):
    # Below 2**53 all binary64 products and all partial sums are exact integers.
    check(X.dtype==W.dtype==np.int64 and X.ndim==2 and X.shape[1]==65 and
          W.shape==(65,M) and np.all((-Q<=X)&(X<=Q)) and np.all(X[:,-1]==Q) and
          np.all((-2*R<=W)&(W<=2*R)),'integer grid')
    return (X.astype(float)@W.astype(float)).astype(np.int64)


def upper(X,T,W,D):
    Z=exact_product(X,W)
    d=exact_product(X,D)
    check(T.shape==Z.shape and np.all((0<=T)&(T<=1)) and np.all(T*K==np.rint(T*K)),'grid target')
    Y=np.rint(T*K).astype(np.int64)
    check(np.max(np.abs(Z))<=2*S//3 and np.max(np.abs(Z+d))<=2*S//3,'convex domain')
    # |sigma(z) - (1/2+z/4)| <= |z|^3/48.
    h=(np.abs(Z)*K+S-1)//S
    err=(h**3+48*K*K-1)//(48*K*K)
    base=K//2-Y
    lo=base+Z*K//(4*S)-err
    hi=base-((-Z)*K//(4*S))+err
    # 1/4 - max(|z|,|z+d|)^2/16 <= derivative <= 1/4.
    w=(np.maximum(np.abs(Z),np.abs(Z+d))*K+S-1)//S
    m=K//4-(w*w+16*K-1)//(16*K)
    dl=np.minimum(d*m,d*(K//4))//S
    dh=-((-np.maximum(d*m,d*(K//4)))//S)
    sq=np.maximum(dl*dl,dh*dh)
    risk=2*np.maximum.reduce([lo*dl,lo*dh,hi*dl,hi*dh])+sq
    return risk.sum(1),sq.sum(1),np.maximum(np.abs(dl),np.abs(dh)).max(1)


def validate(P,Tp,E,Te,W,D):
    check(D.shape==(65,M) and D.dtype==np.int64 and np.all((-L1<=D)&(D<=L1)) and
          np.max(np.sum(np.abs(D),axis=0))<=L1,'row budget')
    old,drift,maximum=upper(P,Tp,W,D)
    check(int(maximum.max())*MAX_DEN<=K,'old maximum')
    check(int(drift.max())*RMS_DEN**2<=M*K*K,'old RMS')
    check(int(old.max())*MSE_DEN<=M*K*K,'old MSE')
    gains,_,_=upper(E,Te,W,D)
    check(sum(map(int,gains))<0,'no certified mean improvement')
    return dict(old_mse_num=old.tolist(),old_msd_num=drift.tolist(),old_max_num=maximum.tolist(),
                edit_mse_num=gains.tolist(),den_mse=M*K*K,den_max=K)


def transaction(P,Tp,E,Te,W,D):
    # Return a new array only. No mutation on refusal or successful publication.
    try:c=validate(P,Tp,E,Te,W,D)
    except Rejected as ex:return W.copy(),dict(status='reject',reason=str(ex))
    return W+D,dict(status='commit',**c)
