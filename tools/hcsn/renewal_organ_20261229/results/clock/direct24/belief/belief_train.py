"""Keep all original targets. Compare adding history variables in the given RMS budget."""
from budget_search import System,TRAIN,checked,verify_linear_infeasibility,require,SOLVER_OPTIONS
from guardwide import materialize,certify,score,outward
import json,gzip,hashlib
import numpy as np
from scipy.optimize import linprog
from fractions import Fraction as F
from clock_draw import save

def bank(x):
    # p/h order pinned by UnknownBayesBank. Joint mass of model and current sign.
    p=np.repeat([.6,.75,.9],4)
    h=np.tile([0.,.02,.1,.3],3)
    plus=np.full((len(x),12),1/24);minus=plus.copy()
    for t in range(x.shape[1]):
        e=np.where(x[:,t,None]>0,p,1-p)
        plus,minus=e*((1-h)*plus+h*minus),(1-e)*((1-h)*minus+h*plus)
        c=(plus+minus).sum(1,keepdims=True)
        plus/=c;minus/=c
    return (plus-minus).sum(1),(plus-minus)/(plus+minus),plus-minus

def extras(b,parts,mass,mode):
    if mode=='b':return b[:,None]
    if mode=='parts':return np.c_[b,parts]
    if mode=='mass':return np.c_[b,mass]
    if mode=='b3':return np.stack([b,b*b*b],axis=1)
    if mode=='none':return np.zeros((len(b),0))
    raise ValueError(mode)

def lower(mat,rhs,old,rms,m):
    keep=np.flatnonzero(m>0)
    B=mat[keep]
    y=list(map(F,m[keep].tolist()))
    r=list(map(F,rms.tolist()))
    d=len(r)
    u=[sum(a*F(b)for a,b in zip(y,col))for col in B.T.tolist()]
    scale=max([F(1)]+[abs(v)/s for v,s in zip(u,r)])
    z=y+[(scale*s+v)/2 for v,s in zip(u,r)]+[(scale*s-v)/2 for v,s in zip(u,r)]+[scale]
    I=np.eye(d)
    A=np.block([[B,np.zeros_like(B)],[-I,I],[I,I],[np.zeros((1,d)),-rms[None]]])
    idx=np.r_[rhs[keep],-old,old,-4.]
    q=verify_linear_infeasibility(A,idx,[a/scale for a in z])
    v=q['weighted_rhs']
    cost=F(int(v['numerator']),int(v['denominator']))+4
    require(q['nonnegative_multipliers']and q['annihilator_is_zero']and (cost>4)==q['verified'],'pft')
    return dict(ids=keep.tolist(),m=m[keep].tolist(),bound=str(cost),lower=outward(cost,-1),
                pft=q['argument_sha256'],excluded=q['verified'])

def probe(a,additional):
    ix=a.active(a.pairs[:4])
    require(a.pairs[:4]==[12010000,12010004,12010007,12010010],'target')
    H=np.column_stack([a.h,additional])
    rms=np.sqrt(np.maximum(np.mean(H*H,axis=0),1e-12))
    # Keep original feature scales bit-exact.
    rms[:24]=a.r
    prior=np.pad(a.prior,((0,0),(0,additional.shape[1])))
    old=prior[1].astype(float)-prior[0].astype(float)
    beta=old*rms
    mat=H[ix]*a.sign[ix,None]
    A=mat/rms
    mu=a.mu[ix]
    out=dict(dim=len(beta),extension_rms=rms[24:].tolist())
    for ratio in (1.1,1.01,1.001,1.0001,1.):
        sol=linprog(np.ones(2*len(beta)),A_ub=np.c_[-A,A],b_ub=A@beta-ratio*mu,bounds=(0,None),
                    method='highs-ds',options=SOLVER_OPTIONS)
        require(sol.success,'solver status is not a proof')
        w=materialize(beta+sol.x[:len(beta)]-sol.x[len(beta):],rms)
        report=certify(w,prior,H[ix],a.sign[ix],mu,rms,4.)
        bound=lower(mat,mu,old,rms,-sol.ineqlin.marginals)
        need=np.where(score(w,H)>0,1,-1)
        out.update(certificate=report,proof=bound,ratio=ratio,
            hits=int((need[a.st]==a.y[a.st]).sum()),field=w.tolist(),
            changed_protected=int((need[a.protected]!=a.old[a.protected]).sum()),
            weight_sha256=hashlib.sha256(w.tobytes()).hexdigest())
        if bound['excluded']or report['accepted']:break
    return out

def run(src,out):
    rows=[json.loads(s)for s in gzip.decompress(checked(src/'TRAIN_EPISODES.jsonl.gz',TRAIN)).splitlines()]
    x=np.array([[1 if u=='+'else -1 for u in r['observations']]for r in rows],dtype='i1')
    require(all(set(r['observations'])<={'+','-'}for r in rows)and x.shape==(384,64),'inputs')
    b=np.array([r['scores']['unknown_bayes']for r in rows])
    fresh,parts,mass=bank(x)
    delta=float(abs(fresh-b).max())
    require(delta<1e-12,'upstream')
    data={}
    for rep in ('hcsn','ewma'):
        a=System(src,rep)
        ix=a.active(a.pairs[:4])
        trials={}
        for mode in ('none','b','b3','parts','mass'):
            r=probe(a,extras(b,parts,mass,mode))
            print(rep,mode,r['proof']['lower'],r['certificate']['stored_rms_coordinate_l1_update'],r['certificate']['accepted'],r['hits'],flush=True)
            trials[mode]=r
        data[rep]=dict(trials=trials,belief_violations=int((a.sign[ix]*b[ix]<a.mu[ix]).sum()))
    save(out,'belief_train.json',dict(delta=delta,tests=data))
