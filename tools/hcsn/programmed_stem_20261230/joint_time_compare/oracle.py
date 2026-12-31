from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/"joint_transport")]
from panel import ACT,NBINS,atom,real_parameters,powers,require

def long_params():
    import numpy as np
    F=np.longdouble
    y=F("0.825")-np.array(["-.8","0",".8"],dtype=F)
    hit=(F(".625")+y/2)*np.exp(-2*y)
    rate=F(".5")+hit
    return np.repeat(rate,5),np.repeat(F(".5")/rate,5)

def reference(tokens,alpha):
    # A backward measure integral in extended precision. Tail mass is explicit.
    import numpy as np
    F=np.longdouble
    seq=tokens[tokens!=ACT][::-1]
    lam,eq=long_params()
    hazard=lam[seq]*atom(F)[seq,4]
    suffix=np.r_[F(0),np.cumsum(hazard,dtype=F)]
    value=eq[seq]
    out=[]
    for v in alpha:
        c=F(v)
        mass=-np.expm1(-c*hazard)*np.exp(-c*suffix[:-1])
        out.append(float((mass*value).sum(dtype=F)+F(".5")*np.exp(-c*suffix[-1])))
    return np.asarray(out,"f8")

def projections(tokens,alpha,dtype):
    import numpy as np
    seq=tokens[tokens!=ACT][::-1]
    tab=atom(dtype)
    hazard=tab[:,0]*tab[:,4]
    # One column for each active event code, one tail indicator and an age coordinate.
    positions=np.r_[dtype(0),np.cumsum(hazard[seq],dtype=dtype)]
    x=np.zeros((len(seq)+1,ACT+2),dtype=dtype)
    x[np.arange(len(seq)),seq]=1
    x[-1,-2]=1
    x[:,-1]=positions
    y=np.zeros((len(alpha),ACT+2),dtype=dtype)
    y[:,:ACT]=np.log(-np.expm1(-alpha[:,None]*hazard[None,:]))
    y[:,-1]=-alpha
    # Shared signed permutation leaves QK products unchanged. The linear maps are written,
    # applied, and checked here. The optional 1/sqrt(d) factor is folded into this convention.
    W=np.roll(np.eye(ACT+2,dtype=dtype),3,axis=1)
    W[::2]*=-1
    value=np.r_[tab[:,1],dtype(.5),dtype(0)][:,None]
    Q=y@W;K=x@W;V=x@value
    logits=Q@K.T
    scores=np.exp(logits)
    scores/=scores.sum(axis=1,keepdims=True)
    return (scores@V).ravel(),dict(active=len(seq),query_dim=Q.shape[1],
            operator_bytes=2*W.nbytes+value.nbytes,expanded_kv_bytes=K.nbytes+V.nbytes,
            workspace_one_logit_matrix=logits.nbytes,ages_bytes=positions.nbytes)

def coupling(tokens,dtype):
    import numpy as np
    from stem import advance
    seq=tokens[tokens!=ACT][:256]
    active=atom(dtype)[seq]
    lam,s,b,k,dt=active.T
    scale=dtype(.625)
    tau=scale*dt
    dx=np.array([-.8,0,.8])[seq//5]
    A=B=None
    a0,b0=.5,.375
    # Independent execution of the repository's real dynamics.
    a_ref=[];b_ref=[]
    for x,t in zip(dx,tau):
        b0,a0=advance(np.array([x]),b0,a0,float(t))
        a_ref.append(float(a0.item()));b_ref.append(float(b0.item()))
    def attend(hazards,values,prior):
        prefix=np.r_[dtype(0),np.cumsum(hazards,dtype=dtype)]
        q=np.column_stack((np.ones(len(seq),dtype=dtype),-prefix[1:]))
        kk=np.column_stack((np.r_[dtype(0),np.log(-np.expm1(-hazards))]+prefix,
                             np.ones(len(seq)+1,dtype=dtype)))
        v=np.r_[dtype(prior),values]
        logits=q@kk.T
        logits[np.triu_indices(len(seq),2,len(seq)+1)]=-np.inf
        score=np.exp(logits)
        return (score/score.sum(axis=1,keepdims=True))@v
    A=attend(lam*tau,s,.5)
    before=np.r_[dtype(.5),A[:-1]]
    gap=abs(lam-dtype(.75))
    g=k*np.exp(-np.minimum(lam,dtype(.75))*tau)*(-np.expm1(-gap*tau))/gap
    width=dtype(.75)*tau
    corrected=b+g*(before-s)/(-np.expm1(-width))
    B=attend(width,corrected,.375)
    blind=attend(width,b,.375)
    drift=np.asarray(b_ref)
    out=dict(active=len(seq),a_max=float(abs(A-a_ref).max()),b_max=float(abs(B-drift).max()),
             missing_coupling_max=float(abs(blind-drift).max()))
    limit=1e-4 if dtype==np.float32 else 1e-10
    require(out["a_max"]<limit and out["b_max"]<limit and out["missing_coupling_max"]>1e-4)
    return out
