"""Dense oracle independent of the hyperbolic pricing formulas."""
import math
import numpy as np
from .oracle import dense_spline as basis


def matrix(g,p,b,q):
    n,m=g.n,g.m
    D,r,c,L,a,d=p[:6]
    z=math.exp(-r*g.dt)
    Z=L-(b+q)/2
    w=basis(np.arange(1,m+1),d/g.dt)
    rho=basis(np.arange(n)+.5,n*(a-(b+q)/2)/Z)
    v=D*n**2/Z**2
    rate=2*v
    Q=np.zeros((n,n))
    Q[0,0]=-rate
    for i in range(1,n):
        P=-(1.-i/n)*(q-b)/g.dt/Z*n/v
        right=v*(-P)/math.expm1(-P) if P else v
        left=v*P/math.expm1(P) if P else v
        Q[i,i-1]+=right
        Q[i-1,i-1]-=right
        Q[i-1,i]+=left
        Q[i,i]-=left
    I=np.eye(n)
    G=np.linalg.solve(I-g.dt*Q,I)
    T=np.zeros((n+m,n+m))
    T[:n,:n]=G
    T[:n,n]=G@rho
    T[n:-1,n+1:]=np.eye(m-1)
    event=rate*g.dt*T[0]
    T[n:]+=np.outer(w,event)
    f=(b+q)/2+(L-(b+q)/2)*g.centers-c
    return z,f,rho,w,T,event,G,Q


def dense(g,p,b,extra=0.):
    z,f,rho,w,T,event,G,Q=matrix(g,p,b,b)
    # Reflect the bottom face and value all active rewards first.
    n,m=g.n,g.m
    Q[0,0]=-Q[1,0]
    U=np.linalg.solve((1-z)*np.eye(n)-g.dt*Q.T,z*g.dt*f)
    K=(sum(z**(j+1)*w[j] for j in range(m))*(rho@U)-U[0])/z
    payoff=(g.dt*f@T[:n])-(K+extra)*event
    rhs=np.stack([payoff,event],axis=1)
    v=np.linalg.solve(np.eye(n+m)-z*T.T,z*rhs)
    # Kill at first hit by removing all event-to-age transitions.
    T[n:]-=np.outer(w,event)
    h=np.linalg.solve(np.eye(n+m)-z*T.T,z*event)
    return np.stack([v[:,0],v[:,0]-v[0,0],h,v[:,1]],axis=1),K


def trajectory(g,p,s,x):
    terms=np.zeros(2)
    def beta(q):return g.ell+(g.upper-g.ell)/(1+math.exp(-q))
    for i,xt in enumerate(x):
        b=beta(s[-2])
        channels=s[:-2]@dense(g,p,b)[0]
        q=s[-2]+g.dt/p[6]*(p[7]+xt+(p[8]-1)*b+p[9]*channels[1]+p[10]*channels[3]+p[11]*s[-1])
        b1=beta(q)
        z,f,rho,w,T,event,_,_=matrix(g,p,b,b1)
        K=dense(g,p,(b+b1)/2)[1]
        E=event@s[:-2]
        s=np.r_[T@s[:-2],q,E/g.dt]
        terms+=z**(i+1)*np.array([g.dt*f@s[:g.n]-K*E,E])
    tail=s[:-2]@dense(g,p,beta(s[-2]))[0][:,[0,3]]
    return terms+math.exp(-p[1]*g.dt*len(x))*tail

