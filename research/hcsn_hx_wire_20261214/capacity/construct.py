"""A time-tied two-layer physical-barrier sequence compiler. No gradients."""
import os
import sys
from pathlib import Path
sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"debt_put"))
import numpy as np
import arc

LAMBDA = .171*2.6


def blocks(T):
    """Column-state equation z+=Az+Bu of one linearized history bank."""
    I = np.eye(T)
    Ws = np.eye(T,k=-1)/LAMBDA
    a = .62-.304*float(arc.CX)-.247*float(arc.PX)
    b = -.304*float(arc.CM)
    # Cancel the first lag for each isolated cell.
    Ws -= I*((a+.35+2.6*b)/LAMBDA)
    ax = np.hstack([a*I,.38*I,b*I+.171*Ws])
    au = np.hstack([.0988*float(arc.PX)*I,.848*I,0.*I])
    am = 2.6*ax+np.hstack([0.*I,0.*I,.35*I])
    A = np.vstack([ax,au,am])
    B = np.zeros(3*T)
    B[0],B[2*T] = 1./2.6,1.
    powers = np.stack([np.linalg.matrix_power(A,j)@B for j in range(T)],1)
    H = powers[2*T:]
    np.testing.assert_allclose(np.diag(H),1.,rtol=0.,atol=1e-13)
    np.testing.assert_allclose(np.tril(H,-1),0.,rtol=0.,atol=1e-13)
    return A,B,Ws,H,powers


def decode(m):
    # The only inter-layer communication, with the actual units of the barrier.
    return (arc.B0+arc.DB*m-arc.B0)/arc.DB


def bottom(T,d,delta):
    _,_,W,H,_ = blocks(T)
    h=(d+1)*T
    p=dict(win=np.zeros((d,h)),w=np.zeros((h,h)),b=np.zeros(h))
    for k in range(d):
        s=slice(k*T,(k+1)*T)
        p["win"][k,k*T]=delta/LAMBDA
        p["w"][s,s]=W.T
    # The clock is autonomous, not supplied as an input.
    p["b"][d*T]=.4
    p["w"][d*T:,d*T:]=np.eye(T,k=1)/LAMBDA
    m = arc.layer(np.zeros((1,T,d)),p,"arc")[0]
    clock = decode(m[0,:,d*T:])
    assert np.all(np.diag(clock)>0) and not np.any(np.triu(clock,1))
    return p,np.linalg.inv(H)/delta,np.linalg.inv(clock)


def ridge_tail(T,start,z,off=-1.):
    """Ideal current and subsequent messages, including all memory effects.

    z is the preactivation at the chosen time. At all other times drive
    both cells in a pair to v=off, exactly in this idealized evaluator.
    """
    x=a=m=0.
    values=[]
    for t in range(T):
        c,p,*_ = arc.channels(.32+x,m)
        r=.65*(p-arc.P0)
        v=np.tanh(z) if t==start else off
        x,a=.62*x+.38*(-.8*(c-arc.C0)-r+a+.45*v),.848*a+.152*r
        m=.35*m+.65*np.tanh(4*x)
        if t>=start:
            values.append(m)
    return np.stack(values,-1)


def table(T,grid,slopes,offsets,off=-1.):
    """Entries [time, point, start, feature], with a shared reference cell."""
    v = grid[:,None]*slopes+offsets
    A = np.zeros((T,len(grid),T,len(slopes)))
    for t in range(T):
        response = ridge_tail(T,t,v,off)-ridge_tail(T,t,0.,off)
        A[t:,:,t,:]=np.moveaxis(response,-1,0)
    return A


def library(T,d=1):
    """Independent targets. Each atom receives a scalar z in [-1,1]."""
    # Output 1 = first * latest. Output 2 = sin(pi*prefix mean).
    # Output 3 = latest - first/2. Directions index physical input time.
    assert d==1
    terms={}
    def add(t,v,k,c):
        if np.max(abs(v))==0:
            return
        key=tuple(v)
        if key not in terms:
            terms[key]=np.zeros((T,3))
        terms[key][t,k]+=c
    I=np.eye(T)
    for t in range(T):
        add(t,(I[0]+I[t])/2,0,1.)
        add(t,(I[0]-I[t])/2,0,-1.)
        add(t,I[:t+1].mean(0),1,1.)
        add(t,I[t],2,1.)
        add(t,I[0],2,-.5)
    directions=np.array(list(terms))[:,:,None]
    return directions,np.stack(list(terms.values()))


def truth(x):
    b=x[:,:,0]
    u=np.cumsum(b,1)/np.arange(1,b.shape[1]+1)
    return np.stack([b[:,:1]*b,np.sin(np.pi*u),b-.5*b[:,:1]],-1)


def scalar_functions(z):
    return np.stack([z*z,np.sin(np.pi*z),z],-1)


def solve(T,N,slope,rcond=1e-8,compensate=True,off=-1.,joint=False):
    """One-dimensional collocation with exact compensation of earlier tails."""
    dirs,targets=library(T)
    grid=np.cos(np.pi*(np.arange(257)+.5)/257)
    slopes=np.full(N,slope)
    offsets=-slopes*np.linspace(-1.25,1.25,N)
    A=table(T,grid,slopes,offsets,off)
    alpha=np.zeros((T,N,len(dirs),3))
    if joint:
        if not compensate:
            raise ValueError("joint solve includes the complete causal tails")
        latest=np.max(np.where(np.any(dirs!=0.,axis=2),np.arange(T),-1),axis=1)
        for t in range(T):
            valid=np.flatnonzero(latest==t)
            if not len(valid):
                continue
            M=A[t:,:,t:,:].reshape((T-t)*len(grid),-1)
            rhs=scalar_functions(grid)[None,:,None,:]*targets[valid,t:].transpose(1,0,2)[:,None]
            ans=np.linalg.lstsq(M,rhs.reshape(len(M),-1),rcond=rcond)[0]
            for j,k in enumerate(valid):
                alpha[t:,:,k]=ans.reshape(T-t,N,len(valid),3)[:,:,j]
        return dirs,targets,slopes,offsets,alpha
    for t in range(T):
        # Prefix residual is known before writing weights of its own block.
        residual=scalar_functions(grid)[:,None,:]*targets[:,t]
        if compensate:
            residual-=np.einsum("zjn,jnrq->zrq",A[t,:,:t,:],alpha[:t])
        values=np.linalg.lstsq(A[t,:,t],residual.reshape(len(grid),-1),rcond=rcond)[0]
        alpha[t]=values.reshape(N,len(dirs),3)
    return dirs,targets,slopes,offsets,alpha


def compile_network(spec,delta=1e-6,K=32.):
    """One fixed parameter dictionary executed by the original arc.network."""
    dirs,targets,slopes,offsets,alpha=spec
    T,N,nd,classes=alpha.shape
    d=dirs.shape[2]
    low,R,clock=bottom(T,d,delta)
    feats,bs,outs=[],[],[]
    for t in range(T):
        block=alpha[t]
        for k in range(nd):
            if not np.any(block[:,k]):
                continue
            assert not np.any(dirs[k,t+1:])
            # [current, previous, ...] reconstructed at the intended time.
            a=np.zeros((d,T))
            a[:,:t+1]=dirs[k,:t+1][::-1].T
            row=(a@R).reshape(-1)
            feats.append(np.column_stack([slopes[:,None]*row,
                        np.broadcast_to(K*clock[:,t],(N,T))]))
            bs.append(offsets-K)
            outs.append(block[:,k])
        # One shared zero-preactivation reference replaces all identical
        # reference cells at a given time.
        feats.append(np.r_[np.zeros(d*T),K*clock[:,t]][None])
        bs.append(np.array([-K]))
        outs.append(-block.sum((0,1))[None])
    win=np.vstack(feats).T
    out=np.vstack(outs)
    p={"series_"+k:v for k,v in low.items()}
    p.update(win=win,w=np.zeros((win.shape[1],win.shape[1])),
             b=np.concatenate(bs),out=np.vstack([np.zeros_like(out),out]),
             bias=np.zeros(classes))
    return p


def stream(p,x,*,exact=False,muted=False):
    low={k:p["series_"+k] for k in ("win","w","b")}
    m=arc.layer(x,low,"arc",exact)[0]
    decoded=decode(m)
    if muted:
        decoded.fill(0.)
    top=arc.layer(decoded,p,"arc",exact)[0]
    h=top.shape[-1]
    return decode(top)@p["out"][h:]+p["bias"]


def ideal(spec,x,off=-1.):
    dirs,_,slopes,offsets,alpha=spec
    T=len(alpha)
    z=np.einsum("rtd,btd->br",dirs,x)
    out=np.zeros((*x.shape[:2],alpha.shape[-1]))
    for t in range(T):
        v=z[...,None]*slopes+offsets
        f=ridge_tail(T,t,v,off)-ridge_tail(T,t,0.,off)
        out[:,t:]+=np.einsum("brnj,nrk->bjk",f,alpha[t])
    return out


if __name__=="__main__":
    T=3
    x=np.random.default_rng(117).uniform(-1,1,(512,T,1))
    for N,slope in ((8,1.),(12,1.),(16,1.5),(24,2.),(32,3.)):
        spec=solve(T,N,slope)
        p=compile_network(spec)
        y=truth(x)
        pred=stream(p,x)
        print(N,slope,p["w"].shape,abs(p["out"]).sum(0),
              np.max(abs(y-pred),axis=(0,1)),abs(pred-ideal(spec,x)).max(),flush=True)
