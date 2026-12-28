"""Decode the retained HCSNQ001 upper boundary alone, without labels or original inputs."""
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[name]="1"
from pathlib import Path
import json
import argparse
import numpy as np
from scipy.special import expit, logit
from scipy.linalg import cho_solve, cho_factor
from scipy.spatial.distance import cdist
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits
from replay import inject, load, locate, replay, compare
from study import SEED, RIDGE, timed, normalize, add_bias

DT = .0125
Q = 1.5*DT


def invert_one(path, pars, start, floor=1.e-12):
    """Replay local law and remove local drive, returning external drive and confidence."""
    n,steps,d=path.shape
    if d!=4 or start not in (0,4):
        raise ValueError("need a single four-cell layer")
    k=(np.sqrt(.25+.25**2)-.5)/.25**2
    grid=.05*(np.arange(40)+.5)
    scale=2*(2*k+np.expm1(-2*k))/k
    call=2*(k*grid+np.expm1(-k*grid))/(k*scale)
    phi=np.exp(-k*grid)
    risk=phi*(2-phi)
    waits=np.exp(-.5*DT*(np.arange(8)+.5))
    discount=np.exp(-.05)
    gains=np.logaddexp(0.,pars[28:44].reshape(8,2))[start:start+4]
    weights=pars[44+start:48+start]
    bias=pars[20+start:24+start]
    b=np.broadcast_to(-.45+.4*expit(pars[68+start:72+start]),(n,4)).copy()
    active=np.zeros((4*n,40))
    age=np.zeros((4*n,8))
    inject(active,b,1.)
    drives=[]
    confidences=[]
    clipped=0
    for normalized_new in np.swapaxes(path,0,1):
        new=.2*(normalized_new+1)-.45
        gap = .2 - b
        h = np.exp(-k*gap)
        psi = h*(2-h)
        amp = (1-discount)/(1-discount*psi)
        intervention = 2*(b+.25**2*k)
        reset = intervention + 2*(k*gap+np.expm1(-k*gap))/k
        waiting = (age @ waits).reshape(n,4)
        a = (active @ call).reshape(n,4)
        a += (waiting*reset-age.sum(axis=1).reshape(n,4)*intervention)/scale
        risk_here = amp*((active @ risk).reshape(n,4)+waiting*psi)
        normalized = 5*(b+.45)-1
        local=bias - gains[:,0]*a + gains[:,1]*risk_here + weights*normalized
        raw_p=((new-b)/Q+b+.45)/.4
        p=np.clip(raw_p,floor,1-floor)
        clipped+=int(np.count_nonzero(raw_p!=p))
        drives.append(logit(p)-local)
        confidences.append(p*(1-p))
        # The exact model satisfies this bound. Severe quantization can violate it.
        velocity=np.clip((new-b)/DT,-.6,.6)
        rel=(-.5-velocity.ravel())/.1
        right,left=12.5+rel,12.5-rel
        nxt=(1-DT*25.)*active
        nxt[:,0]-=DT*right*active[:,0]
        nxt[:,-1]-=DT*left*active[:,-1]
        nxt[:,1:]+=(DT*right)[:,None]*active[:,:-1]
        nxt[:,:-1]+=(DT*left)[:,None]*active[:,1:]
        inject(nxt,new,age[:,0].reshape(n,4))
        age[:,:-1]=age[:,1:]
        age[:,-1]=DT*25.*active[:,0]
        active=nxt
        b=new
    return np.stack(drives,axis=1),np.stack(confidences,axis=1),clipped


def recover(top, pars, repeats=10):
    """Only uses the transmitted upper layer, model constants and known clock law."""
    n,t,d=top.shape
    steps=t//repeats
    if steps!=8 or d!=4 or t!=steps*repeats or repeats<2:
        raise ValueError("requires 8 coordinate frames with at least two ticks each")
    u=pars[:20].reshape(4,5)
    v=pars[52:68].reshape(4,4)
    drive,_,c2=invert_one(top,pars,4)
    lower=drive @ np.linalg.inv(v.T)
    # The first entry is the known initial boundary. The final missing tick is redundant.
    lower=np.clip(lower[:,1:],-1.,1.)
    xdrive,reliability,c1=invert_one(lower,pars,0)
    clock=np.linspace(-1.,1.,8).astype(np.float32).astype(float)
    rhs=xdrive-np.repeat(clock,repeats)[:t-1,None]*u[:,4]
    # Solve both unrestricted 4-vectors and coordinate-constrained 2-vectors.
    unconstrained=[]
    lhs=np.zeros((8,4,16))
    for j in range(steps):
        s=slice(j*repeats,(j+1)*repeats)
        unrestricted=rhs[:,s].mean(1) @ np.linalg.inv(u[:,:4].T)
        unconstrained.append(unrestricted)
        lhs[j,:,2*j:2*j+2]=u[:,:2]
        if j:
            lhs[j,:,2*j:2*j+2]+=u[:,2:4]
            lhs[j,:,2*j-2:2*j]-=u[:,2:4]
    coeff=np.repeat(lhs,repeats,axis=0)[:t-1].reshape(-1,16)
    conf=reliability.reshape(n,-1)
    mtx=coeff.T[None,:,:]*(conf[:,None,:]**2)
    gram=mtx @ coeff
    right=mtx @ rhs.reshape(n,-1,1)
    clean=np.linalg.solve(gram+1e-15*np.eye(16),right).reshape(n,8,2)
    diff=np.diff(clean,axis=1,prepend=clean[:,:1])
    return np.concatenate((clean,diff),axis=2),np.stack(unconstrained,axis=1),dict(
        lower_probability_clips=c1,upper_probability_clips=c2,
        upper_weight_condition=float(np.linalg.cond(v)),
        lower_weight_condition=float(np.linalg.cond(u[:,:4])),
        kinematic_condition=float(np.linalg.cond(lhs.reshape(-1,16))))


def features(x):
    # The clock is constant across rows, retained for consistent distance scale.
    clock=np.broadcast_to(np.linspace(-1.,1.,8),(len(x),8))
    return np.concatenate((x,clock[:,:,None]),axis=2).reshape(len(x),40)


def classify(x,y):
    output=[]
    for train,test in StratifiedKFold(5,shuffle=True,random_state=SEED).split(x,y):
        z=add_bias(normalize(x,train))
        k=np.exp(-.5*cdist(z[train],z[train],"sqeuclidean"))
        np.fill_diagonal(k,1+RIDGE)
        w=cho_solve(cho_factor(k),np.eye(10)[y[train]])
        pred=np.exp(-.5*cdist(z[test],z[train],"sqeuclidean"))@w
        output.extend((pred.argmax(1)==y[test]).tolist())
    return int(sum(output))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixtures')
    parser.add_argument('--output',type=Path,default=Path('inverse.json'))
    args=parser.parse_args()
    info={}
    for tag in ('trained_raw','trained_anchored_folded'):
        x,y,r,w,ref=load(locate(args.fixtures),tag)
        top,_,logits,stats=replay(x,w,r)
        compare(tag,y,logits,ref,stats)
        out=dict(original_correct=classify(x.reshape(len(x),40),y))
        if not np.allclose(x[:,:,4],np.linspace(-1,1,8),atol=1e-7,rtol=0):
            raise ValueError("unrecognized clock")
        dx=np.diff(x[:,:,:2],axis=1,prepend=x[:,:1,:2])
        out["kinematic_error"]=float(np.max(np.abs(dx-x[:,:,2:4])))
        for dtype in ('float64','float32','float16'):
            transmitted=top.astype(dtype).astype(float)
            (restored,free,m),ms=timed(lambda:recover(transmitted,w,r),2)
            error=np.abs(restored-x[:,:,:4])
            coords=np.abs(restored[:,:,:2]-x[:,:,:2])
            m.update(inversion_ms=ms, coordinate_rms=float(np.sqrt(np.mean(coords**2))),
                     max_coordinate_error=float(coords.max()),max_feature_error=float(error.max()),
                     unconstrained_error=float(np.max(np.abs(free-x[:,:,:4]))),
                     exact_grid_rows=int(np.sum(coords.max(axis=(1,2))<.01)),
                     correct=classify(features(restored),y))
            out[dtype]=m
            print(tag,dtype,m,flush=True)
        info[tag]=out
    args.output.write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
