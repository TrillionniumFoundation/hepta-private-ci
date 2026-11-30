"""Forward directional derivative of a two-layer reset Brownian-reserve encoder."""
import numpy as np
from scipy.special import ndtr
from stack import GRID, EDGE, SIGMA, DT, MU, WALL_GAIN, NORM, basis, initial

BASE=np.array([.20,.14,.14])
W=SIGMA*np.sqrt(DT)
INV=1/(SIGMA*SIGMA)
SQN=1/np.sqrt(2*np.pi)
def dotlast(a,b):return np.einsum('...i,i->...',a,b)
def gaussian(z):return SQN*np.exp(-.5*z*z)

def single(state,derivative,drive,ddrive,wall,dwall,be,bq,g,dg):
    live,r,old=state;dlive,dr,dold=derivative
    pm=dotlast(live,be)*np.exp(old);qm=dotlast(live,bq)*np.exp(old)
    dpm=dotlast(dlive,be)*np.exp(old)+pm*dold
    dqm=dotlast(dlive,bq)*np.exp(old)+qm*dold
    mu=MU+g[0]*drive-g[1]*(pm-be[3])-g[2]*(qm-bq[3])
    dmu=dg[0]*drive+g[0]*ddrive-dg[1]*(pm-be[3])-g[1]*dpm-dg[2]*(qm-bq[3])-g[2]*dqm
    x=GRID-(wall-old)[...,None];pos=x>0
    margin=np.min(np.abs(x))
    dx=np.where(pos,(dold-dwall)[...,None],0.);x=np.maximum(x,0.)
    mu=mu[...,None];dmu=dmu[...,None];im=np.exp(-2*mu*x*INV)
    dim=-2*im*INV*(dmu*x+mu*dx)
    # Cumulative killed law at finite bin boundaries. Code the right tail explicitly.
    a=(EDGE[:-1]-x[...,None]-(mu*DT)[...,None])/W
    b=(EDGE[:-1]+x[...,None]-(mu*DT)[...,None])/W
    pa=ndtr(a);pb=ndtr(b)
    cdf=pa-im[...,None]*pb
    dcdf=gaussian(a)*((-dx-dmu*DT)/W)[...,None]-dim[...,None]*pb-im[...,None]*gaussian(b)*((dx-dmu*DT)/W)[...,None]
    cdf=np.concatenate((cdf,(1-im)[...,None]),axis=-1)
    dcdf=np.concatenate((dcdf,(-dim)[...,None]),axis=-1)
    ker=np.where(pos[...,None],np.diff(cdf,axis=-1),0.)
    dker=np.where(pos[...,None],np.diff(dcdf,axis=-1),0.)
    z=(-x-mu*DT)/W;v=(-x+mu*DT)/W
    hit=np.where(pos,ndtr(z)+im*ndtr(v),1.)
    dhit=np.where(pos,gaussian(z)*(-dx-dmu*DT)/W+dim*ndtr(v)+im*gaussian(v)*(-dx+dmu*DT)/W,0.)
    project=lambda p,k:np.einsum('...i,...ij->...j',p,k)
    take=lambda p,h:np.einsum('...i,...i->...',p,h)
    new=project(live,ker);dnew=project(dlive,ker)+project(live,dker)
    eh=take(live,hit);deh=take(dlive,hit)+take(live,dhit)
    new[...,3]+=r;dnew[...,3]+=dr
    ew=np.exp(wall)/NORM;e=dotlast(new,be)*ew;q=dotlast(new,bq)*ew
    port=np.stack((eh,dotlast(new,GRID)/GRID[-1],(wall/WALL_GAIN+1)/2,e,q),axis=-1)
    tangent=np.stack((deh,dotlast(dnew,GRID)/GRID[-1],dwall/(2*WALL_GAIN),
                      dotlast(dnew,be)*ew+e*dwall,dotlast(dnew,bq)*ew+q*dwall),axis=-1)
    return (new,eh,wall),(dnew,deh,dwall),port,tangent,margin

def propagate(data,curve,g=BASE,dg=np.zeros(3),direction=None):
    u=np.tanh(data);du=np.zeros_like(u) if direction is None else (1-u*u)*direction
    be,bq=basis(curve,"price_two")
    packs=[];derivs=[];contact=np.inf
    for lo in range(0,len(u),32):
        a=u[lo:lo+32];da=du[lo:lo+32];shape=a[:,0].shape
        one=initial(shape);two=initial(shape)
        d1=tuple(np.zeros_like(v) for v in one);d2=tuple(np.zeros_like(v) for v in two)
        ports=[];tangents=[]
        for t in range(20):
            if shape[1]==1:
                s=a[:,t-1] if t else np.zeros(shape);ds=da[:,t-1] if t else np.zeros(shape)
            else:
                s=np.roll(a[:,t],-1,axis=1);ds=np.roll(da[:,t],-1,axis=1)
            one,d1,h,dh,m1=single(one,d1,a[:,t],da[:,t],WALL_GAIN*s,WALL_GAIN*ds,be,bq,g,dg)
            inp=np.tanh(2*(h[...,0]-.10)+h[...,1]-.45+h[...,3]-h[...,4])
            dinp=(1-inp**2)*(2*dh[...,0]+dh[...,1]+dh[...,3]-dh[...,4])
            b=np.tanh(.75*(2*h[...,2]-1)+h[...,0]-.10)
            db=(1-b**2)*(1.50*dh[...,2]+dh[...,0])
            two,d2,h,dh,m2=single(two,d2,inp,dinp,WALL_GAIN*b,WALL_GAIN*db,be,bq,g,dg)
            contact=min(contact,m1,m2);ports.append(h);tangents.append(dh)
        for buf,tr in [(packs,ports),(derivs,tangents)]:
            avg=np.stack(tr,axis=1).reshape(shape[0],4,5,shape[1],5).mean(axis=2)
            buf.append(avg.reshape(shape[0],-1))
    return np.concatenate(packs),np.concatenate(derivs),contact
