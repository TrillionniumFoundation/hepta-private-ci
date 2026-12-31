"""Fixed, label-free interventions on the actually present PenDigits circuit."""
import numpy as np
from scipy.special import erfc
VARIANTS=("baseline","impute_z","impute_a","impute_b","memoryless","no_replenishment","collapse_opposition","constant_firstpass_drive")

def require(ok,message):
    if not ok: raise ValueError(message)

def columns(name):
    require(name in ("impute_z","impute_a","impute_b"),"fixed parameter mask")
    phase=np.arange(160)%20
    return np.flatnonzero(phase<4 if name=="impute_z" else ((phase>=4)&(phase<12) if name=="impute_a" else phase>=12))

def renewal_state(h,replenishment=.5,memoryless=False):
    require(h.dtype==np.float64 and h.ndim==3 and h.shape[1:]==(8,8) and np.isfinite(h).all() and ((h>=0)&(h<=1)).all(),"finite bounded signed drives")
    require(replenishment in (0.,.5),"declared replenishment")
    a=np.ones_like(h[:,0]);b=np.zeros_like(a);trajectory=[];beta=.75;decay_b=np.exp(-beta)
    for k in range(8):
        if memoryless: a[:]=1.;b[:]=0.
        H=h[:,k];lam=replenishment+H;aeq=np.divide(replenishment,lam,out=np.zeros_like(lam),where=lam!=0)
        shift=np.abs(lam-beta)
        integ=np.exp(-np.minimum(lam,beta))*np.divide(-np.expm1(-shift),shift,out=np.ones_like(shift),where=shift!=0)
        b=decay_b*b+(1-decay_b)*H*(.75+.25*aeq)+beta*.25*H*(a-aeq)*integ
        a=aeq+np.exp(-lam)*(a-aeq);trajectory.append(np.concatenate([a,b],axis=-1))
    state=np.stack(trajectory,axis=1)
    require(np.isfinite(state).all() and ((state>=0)&(state<=1)).all(),"state invariant")
    return state

def drive_for(source,name):
    h=source["drive"].reshape(-1,8,8).copy()
    if name=="collapse_opposition":
        pair=.5*(h[:,:,:4]+h[:,:,4:]);h[:,:,:4]=pair;h[:,:,4:]=pair
    if name=="constant_firstpass_drive": h[:]=float(erfc(1./np.sqrt(2.)))
    return h

def features_for(source,name,mean):
    require(name in VARIANTS,"fixed variant")
    if name=="baseline": return source["mixed"].copy()
    if name.startswith("impute_"):
        f=source["mixed"].copy();c=columns(name);f[:,c]=mean[c];return f
    state=renewal_state(drive_for(source,name),0. if name=="no_replenishment" else .5,name=="memoryless")
    return np.concatenate([source["relative"].reshape(-1,8,4),1.7*state],axis=2).reshape(-1,160)

def materialize_imputation(bank,name,mean):
    c=columns(name);edited={k:v.copy() for k,v in bank.items()}
    edited["mixed_b"]+=bank["mixed_W"][:,c]@mean[c];edited["mixed_W"][:,c]=0.
    require(np.isfinite(edited["mixed_b"]).all(),"finite bias compensation")
    return edited
