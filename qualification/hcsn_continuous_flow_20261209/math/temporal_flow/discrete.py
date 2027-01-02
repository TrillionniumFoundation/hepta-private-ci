"""Exact frozen discrete tables plus a conditional moving-wall backward value.

A stage pays dt times the end-of-step active reward and charges K per emitted
unit. A waiting slot indexed j=1 is released in the *next* implicit balance.
The matched K here is a finite-mesh reflection condition.
"""
import numpy as np
from scipy.linalg import solve_banded
from . import flow as F


def tables(g,p,b):
    D,r,c,L,a,d=p[:6]
    eD,er,ec,eL,ea,ed,eb=F.I7
    z=np.exp(-r*g.dt)
    dz=-g.dt*z*er
    chi=-np.expm1(-r*g.dt)/g.dt
    dchi=z*er
    k=np.sqrt(chi/D)
    dk=.5*k*(dchi/chi-eD/D)
    Z=L-b
    dZ=eL-eb
    u=.5*k*Z/g.n
    du=.5*(dk*Z+k*dZ)/g.n
    W=2*g.n*np.arcsinh(u)
    dW=2*g.n*du/np.sqrt(1.+u*u)
    x=g.centers
    f=b+Z*x-c
    df=eb-ec+x[:,None]*dZ
    v=(.5-x)*W
    corr=np.sinh(v)/(k*np.cosh(.5*W))
    dcorr=(((.5-x)*np.cosh(v)/(k*np.cosh(.5*W)))[:,None]*dW
           -corr[:,None]*(dk/k+.5*np.tanh(.5*W)*dW))
    U=(z/chi)*(f+corr)
    dU=(z/chi)*(df+dcorr)+U[:,None]*(dz/z-dchi/chi)
    psi=np.cosh(W*(1-x))/(np.cosh(W)*np.cosh(W/(2*g.n)))
    dpsi=(psi*((1-x)*np.tanh(W*(1-x))-np.tanh(W)
                -np.tanh(W/(2*g.n))/(2*g.n)))[:,None]*dW
    xa=(a-b)/Z
    dxa=(ea-eb-xa*dZ)/Z
    rho,drho=F.spline(g.n*(x-xa))
    drho=-g.n*drho[:,None]*dxa
    w,dw=F.waiting(g,p)
    disc=np.exp(-r*g.times)
    eta=w@disc
    deta=(dw@disc)*ed-(w@(g.times*disc))*er
    Ua=rho@U
    dUa=rho@dU+U@drho
    h=z*psi
    dh=z*dpsi+psi[:,None]*dz
    ha=rho@h
    dha=rho@dh+h@drho
    eta1=eta/z
    deta1=deta/z-eta1*dz/z
    K=eta1*Ua-U[0]/z
    dK=eta1*dUa+Ua*deta1-dU[0]/z+U[0]*dz/z**2
    den=1-eta1*ha
    dden=-deta1*ha-eta1*dha
    if den<=0 or K<=0:raise ValueError('requires positive K and denominator')
    remain=g.times-g.dt
    charges=np.exp(-r*remain)
    fullU=np.r_[U,charges*Ua]
    fullh=np.r_[h,charges*ha]
    dUall=np.vstack((dU,charges[:,None]*(dUa-remain[:,None]*Ua*er)))
    dhall=np.vstack((dh,charges[:,None]*(dha-remain[:,None]*ha*er)))
    tab=np.stack((fullU,fullU-U[0],fullh,fullh/den),axis=1)
    jac=np.stack((dUall,dUall-dU[0],dhall,dhall/den-fullh[:,None]*dden/den**2),axis=1)
    return tab,jac,K,dK


def observe(g,p,s):
    b,db=g.wall(s[-2])
    tab,jac,K,dK=tables(g,p,b)
    v=np.r_[b,s[-1],s[:-2]@tab,K]
    H=np.zeros((len(v),g.size+6))
    H[0,g.size-2]=db
    H[1,g.size-1]=1.
    H[2:6,:g.size-2]=tab.T
    du=np.vstack((np.einsum('i,ijk->jk',s[:-2],jac),dK))
    H[2:,g.size-2]=du[:,6]*db
    H[2:,g.size:]=du[:,:6]
    return v,H


def rollout(g,p,s,x,*,prescribed=False):
    g.check(p)
    s=np.asarray(s,dtype=float)
    if s.shape!=(g.size,) or np.any(s[:-2]<0) or not np.isfinite(s).all():
        raise ValueError('finite nonnegative masses required')
    states=[s]
    vals=[]
    jac=[]
    ops=[]
    for xt in x:
        y,H=observe(g,p,states[-1])
        st,op=F.step(g,p,states[-1],xt,(y,H),prescribed=prescribed)
        states.append(st)
        vals.append(y)
        jac.append(H)
        ops.append(op)
    y,H=observe(g,p,states[-1])
    vals.append(y)
    jac.append(H)
    return F.Path(np.array(states),np.array(vals),jac,ops)


def conditional(g,p,path,extra_cost=0.):
    """Evaluate prescribed wall path with a permanently frozen tail.

    Shift extra_cost affects each preterminal event and the infinitely
    continued tail events. It leaves every transition and the chosen wall
    path fixed. Return rows U and discounted repeated counts at each time.
    """
    z=np.exp(-p[1]*g.dt)
    n=g.n
    tab=tables(g,p,path.values[-1,0])[0]
    tail=tab[:,[0,3]]
    tail[:,0]-=extra_cost*tail[:,1]
    seq=[tail]
    for i in range(len(path.maps)-1,-1,-1):
        op=path.maps[i]
        bmid=(path.values[i,0]+path.values[i+1,0])/2
        reward=bmid+(p[3]-bmid)*g.centers-p[2]
        K=tables(g,p,bmid)[2]
        rhs=tail[:n].copy()
        rhs[:,0]+=g.dt*reward
        rhs[0]+=g.dt*op.lam*(op.w@tail[n:]+np.array([-K-extra_cost,1.]))
        U=z*solve_banded((1,1),F.transpose_bands(op.A),rhs)
        tail=np.vstack((U,op.rho@U,z*tail[n:-1]))
        seq.append(tail)
    return np.array(seq[::-1])


def totals(g,p,path,*,adjoint=True):
    """Moving-wall discounted active reward minus costs, plus event counts.

    Gradient includes state, controller, geometry, midpoint K, reward, terminal
    table, and the discount. The terminal continuation is infinite at fixed b.
    """
    n=g.n
    abar=np.zeros((2,)+path.states.shape)
    ybar=np.zeros((2,)+path.values.shape)
    direct=np.zeros((2,len(p)))
    out=np.zeros(2)
    for j in range(1,len(path.states)):
        b=(path.values[j-1,0]+path.values[j,0])/2
        f=b+(p[3]-b)*g.centers-p[2]
        t=j*g.dt
        z=np.exp(-p[1]*t)
        m=path.states[j,:n]
        E=g.dt*path.states[j,-1]
        _,_,K,dK=tables(g,p,b)
        d=z*np.array([g.dt*(f@m)-K*E,E])
        out+=d
        if adjoint:
            direct[:,1]-=t*d
            direct[0,3]+=z*g.dt*(m@g.centers)
            direct[0,2]-=z*g.dt*m.sum()
            direct[0,:6]-=z*E*dK[:6]
            ybar[0,j-1:j+1,0]+=.5*z*(g.dt*(m@(1.-g.centers))-E*dK[6])
            abar[0,j,:n]+=z*g.dt*f
            abar[:,j,-1]+=z*g.dt*np.array([-K,1.])
    t=g.dt*len(path.maps)
    z=np.exp(-p[1]*t)
    tail=z*path.values[-1,[2,5]]
    out+=tail
    if not adjoint:return out
    direct[:,1]-=t*tail
    ybar[0,-1,2]+=z
    ybar[1,-1,5]+=z
    grads=[]
    for i in (0,1):
        s,v,x=path.vjp(abar[i],ybar[i])
        grads.append(np.r_[s,v+direct[i],x])
    return out,np.array(grads),abar,ybar,direct

