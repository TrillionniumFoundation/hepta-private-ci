"""Bounded leaky guard and complete delayed stationary linearization."""
import numpy as np
from scipy.optimize import root
from scipy.linalg import null_space
from . import flow as F, discrete as D, network as B

G=B.G
N=G.size
WIDTH=2*N+32


def local(p,s,drive,obs):
    y,H=obs
    q=s[-2]
    w=p[8:].copy()
    w[0]-=1.
    R=drive+p[7]+w@y[B.OBS]
    target=2*np.tanh(.5*R)
    a=np.exp(-G.dt/p[6])
    q1=a*q+(1-a)*target
    st,op=F.step(G,p,s,q1,obs,prescribed=True)
    gain=(1-a)*(1.-.25*target*target)
    # Replace the derivative for an externally prescribed coordinate by
    # the derivative of the entire bounded response that supplied it.
    qr=op.qr
    qr[:N+6]=gain*(w@H[B.OBS])
    qr[N-2]+=a
    qr[N+6]=(q-target)*a*G.dt/p[6]**2
    qr[N+7]=gain
    qr[N+8:-1]=gain*y[B.OBS]
    qr[-1]=gain
    return st,op


def forward(c,x,start=B.INIT):
    x=np.asarray(x,dtype=float)
    T=len(x)
    if x.shape!=(T,) or np.shape(start)!=B.INIT.shape or np.any(start[:,:-2]<0):
        raise ValueError('invalid drive or initial states')
    states=np.zeros((T+1,2,N))
    states[0]=start
    sig=np.zeros((T+1,2,len(F.OUTPUT)))
    H=[]
    ops=[]
    mean=np.zeros((T,2,4))
    dmean=np.zeros_like(mean)
    for t in range(T+1):
        hh=[]
        oo=[]
        for i in range(2):
            o=D.observe(G,c.p[i],states[t,i])
            sig[t,i]=o[0]
            hh.append(o[1])
            if t==T:continue
            for m in range(1,min(t,4)+1):
                v=(sig[t-m,1-i,B.OBS]-B.BASE[1-i])*B.SCALE
                mean[t,i]+=c.weights[i,m-1]*v
                dmean[t,i]+=c.slopes[i,m-1]*v
            u=(x[t] if i==0 else 0.)+c.W[i]@mean[t,i]
            states[t+1,i],op=local(c.p[i],states[t,i],u,o)
            oo.append(op)
        H.append(hh)
        if t<T:ops.append(oo)
    score=c.v[-1]+c.v[:4]@((sig[-1,1,B.OBS]-B.BASE[1])*B.READ)
    return B.Trace(c,states,sig,H,ops,mean,dmean,float(score))


def join(s,h):
    return np.r_[s.ravel(),h.ravel()]


def split(v):
    return v[:2*N].reshape(2,N),v[2*N:].reshape(2,4,4)


def silent_transition(c,v,*,linear=False):
    s,h=split(v)
    new=np.zeros_like(s)
    next_h=np.zeros_like(h)
    ls=[]
    for i in range(2):
        o=D.observe(G,c.p[i],s[i])
        drive=c.W[i]@(c.weights[i]@h[1-i])
        st,op=local(c.p[i],s[i],drive,o)
        new[i]=st
        next_h[i,0]=(o[0][B.OBS]-B.BASE[i])*B.SCALE
        next_h[i,1:]=h[i,:-1]
        ls.append((o[1],op))
    if not linear:return join(new,next_h)
    def tangent(x):
        ds,dh=split(x)
        sn=np.zeros_like(ds)
        hn=np.zeros_like(dh)
        for i in range(2):
            H,T=ls[i]
            drive=c.W[i]@(c.weights[i]@dh[1-i])
            sn[i]=T.jvp(ds[i],np.zeros(12),drive)
            hn[i,0]=(H[B.OBS,:N]@ds[i])*B.SCALE
            hn[i,1:]=dh[i,:-1]
        return join(sn,hn)
    L=np.stack([tangent(row) for row in np.eye(WIDTH)],axis=1)
    return join(new,next_h),L


def primal_extension(c,v):
    # Algebraic extension for derivative checks at empty waiting slots.
    # Negative perturbations to empty slots do not define physical states.
    s,h=split(v)
    out=[]
    hh=[]
    for i in range(2):
        p=c.p[i]
        y=D.observe(G,p,s[i])[0]
        drive=c.W[i]@(c.weights[i]@h[1-i])
        u=drive+p[7]+p[8:]@y[B.OBS]-y[0]
        a=np.exp(-G.dt/p[6])
        q1=a*s[i,-2]+(1.-a)*2.*np.tanh(.5*u)
        b1=G.wall(q1)[0]
        A,rho,lam,*_=F.geometry(G,p,y[0],b1)
        shift=np.diag(A[1])+np.diag(A[2,:-1],-1)+np.diag(A[0,1:],1)
        active=np.linalg.solve(shift,s[i,:G.n]+s[i,G.n]*rho)
        w,_=F.waiting(G,p)
        E=G.dt*lam*active[0]
        wait=np.r_[s[i,G.n+1:-2],0.]+w*E
        out.append(np.r_[active,wait,q1,E/G.dt])
        hh.append(np.vstack(((y[B.OBS]-B.BASE[i])*B.SCALE,h[i,:-1])))
    return join(np.stack(out),np.stack(hh))


def stationary_vector(c,q):
    s=np.array([F.equilibrium(G,c.p[i],q[i]) for i in range(2)])
    out=np.array([D.observe(G,c.p[i],s[i])[0][B.OBS] for i in range(2)])
    h=np.repeat(((out-B.BASE)*B.SCALE)[:,None,:],4,axis=1)
    return join(s,h)


def find(c):
    def residual(q):
        v=stationary_vector(c,q)
        k=silent_transition(c,v)
        return split(k)[0][:,-2]-q
    qs=[]
    runs=[]
    for init in [[0.,0.],[-1.8,-1.8],[-1.8,1.8],[1.8,-1.8],[1.8,1.8]]:
        fit=root(residual,np.array(init),tol=1.e-11)
        norm=float(abs(fit.fun).max())
        valid=norm<1e-10 and abs(fit.x).max()<2.
        runs.append(dict(start=init,end=fit.x.tolist(),residual=norm,accepted=bool(valid)))
        if valid and all(np.linalg.norm(fit.x-x)>1e-7 for x in qs):qs.append(fit.x)
    return runs,qs


def diagnostics(c,q):
    v=stationary_vector(c,q)
    val,L=silent_transition(c,v,linear=True)
    W=np.zeros((2,WIDTH))
    W[0,:N-2]=1.
    W[1,N:2*N-2]=1.
    Z=null_space(W)
    tangent=Z.T@L@Z
    e=np.linalg.eigvals(tangent)
    radius=float(max(abs(e)))
    hz=[]
    for t in [1,2,4,8,16,32,64,100]:
        hz.append(float(np.linalg.norm(np.linalg.matrix_power(tangent,t),2)))
    step=1e-6
    J=np.stack([(primal_extension(c,v+step*d)-primal_extension(c,v-step*d))/(2*step)
                 for d in np.eye(WIDTH)],axis=1)
    fd=float(np.max(abs(J-L)/(1+abs(L))))
    residual=float(np.max(abs(val-v)))
    mass=float(abs(W@L-W).max())
    return dict(q=q.tolist(),radius=radius,stationarity=residual,linear_mass=mass,
        jacobian_error=fd,amplification_powers=[1,2,4,8,16,32,64,100],amplification=hz,
        passed=bool(fd<2.e-6 and mass<2.e-9 and residual<2.e-9))

