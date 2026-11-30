"""Finite-volume-like bin projection of exact absorbing Brownian steps and discrete reset."""
import numpy as np
from scipy.special import ndtr

GRID=np.array([.035,.110,.185,.260,.335,.410,.485,.560])
EDGE=np.r_[0.,(GRID[:-1]+GRID[1:])/2,np.inf]
SIGMA=.23
DT=.12
MU=.08-.02-SIGMA**2/2
WALL_GAIN=.18
NORM=np.exp(WALL_GAIN)


def basis(curve,kind):
    p=curve.ref
    e=curve.equity(GRID);q=curve.put(GRID,p.boundary,p.gamma)
    if kind=="poly_two":
        u=(GRID-GRID[0])/(GRID[-1]-GRID[0])
        e0=e[0]/e[-1];qend=q[-1]/q[0]
        return e0+(1-e0)*u*u,qend+(1-qend)*(1-u)**2
    return e/e[-1],q/q[0]


def initial(shape):
    p=np.zeros(shape+(len(GRID),));p[...,3]=1.
    return p,np.zeros(shape),np.zeros(shape)


def cell(state,drive,wall,be,bq,mode):
    p,refrac,old=state
    ebar=np.einsum('...i,i->...',p,be)*np.exp(old)
    qbar=np.einsum('...i,i->...',p,bq)*np.exp(old)
    drift=MU+.20*drive
    if mode!="no_feedback":
        # Greater continuation or run signal lowers reserve relative to a reset operating point.
        drift=drift-.14*(ebar-be[3])-.14*(qbar-bq[3])
    start=GRID-(wall-old)[...,None]
    positive=start>0
    x=np.maximum(start,0)
    width=SIGMA*np.sqrt(DT);mean=drift*DT
    factor=np.exp(-2*drift[...,None]*x/SIGMA**2)
    main=ndtr((EDGE-x[...,None]-mean[...,None,None])/width)
    image=ndtr((EDGE+x[...,None]-mean[...,None,None])/width)
    k=(np.diff(main,axis=-1)-factor[...,None]*np.diff(image,axis=-1))*positive[...,None]
    tiny=float(min(0.,k.min()))
    if tiny < -4e-14:raise ArithmeticError("nonnegative killed kernel")
    k=np.maximum(k,0.)
    f=np.where(positive,ndtr((-x-mean[...,None])/width)+factor*ndtr((-x+mean[...,None])/width),1.)
    discrepancy=float(abs(k.sum(axis=-1)+f-1).max())
    new_live=np.einsum('...i,...ij->...j',p,k)
    hit=np.einsum('...i,...i->...',p,f)
    if mode=="no_reset":
        held=refrac+hit
    else:
        new_live[...,3]+=refrac
        held=hit
    mass=float(abs(held+new_live.sum(axis=-1)-1.).max())
    e=np.einsum('...i,i->...',new_live,be)*np.exp(wall)/NORM
    q=np.einsum('...i,i->...',new_live,bq)*np.exp(wall)/NORM
    m=np.einsum('...i,i->...',new_live,GRID)/GRID[-1]
    port=np.stack((hit,m,(wall/WALL_GAIN+1)/2,e,q),axis=-1)
    return (new_live,held,wall),port,np.array([mass,discrepancy,abs(tiny)])


def encode(data,kind,curve):
    # data [examples, time, channels], normalized from training moments.
    u=np.tanh(data)
    if kind=="raw":
        return np.rint(255*(u+1)/2).transpose(0,2,1).reshape(len(u),-1)/255,{}
    if kind=="lif":
        acc=np.zeros((len(u),u.shape[-1],4));ports=[]
        for t in range(20):
            v=.82*acc+(.5+.45*u[:,t])[...,None]*np.array([.45,.8,1.2,1.6])
            fired=v>=1.;acc=v-fired
            ports.append(np.concatenate(((u[:,t,...,None]+1)/2,fired.astype(float)),axis=-1))
        packet=np.stack(ports,axis=1).reshape(len(u),4,5,u.shape[-1],5).mean(axis=2)
        return np.rint(packet.reshape(len(u),-1)*255)/255,{}
    be,bq=basis(curve,kind)
    fn=[];checks=np.zeros(3);hit_total=0.;terminal=0.;num=0
    for begin in range(0,len(u),64):
        value=u[begin:begin+64]
        shape=value[:,0].shape
        one=initial(shape);two=initial(shape);ports=[]
        for t in range(20):
            if shape[1]==1:
                driver=value[:,t-1] if t else np.zeros(shape)
            else:
                driver=np.roll(value[:,t],-1,axis=1)
            wall=WALL_GAIN*driver
            one,h,ck=cell(one,value[:,t],wall,be,bq,kind)
            checks=np.maximum(checks,ck)
            if kind=="single_price":
                observed=h
            else:
                # The second layer receives only first-layer messages.
                if kind=="wall_only":u2=2*h[...,2]-1;wall2=WALL_GAIN*u2
                else:
                    u2=np.tanh(2.0*(h[...,0]-.10)+(h[...,1]-.45)+(h[...,3]-h[...,4]))
                    wall2=WALL_GAIN*np.tanh(.75*(2*h[...,2]-1)+(h[...,0]-.10))
                two,observed,ck=cell(two,u2,wall2,be,bq,kind)
                checks=np.maximum(checks,ck)
            ports.append(observed)
        p=np.stack(ports,axis=1)
        hit_total+=p[:,:,:,0].sum();num+=shape[0]*shape[1]
        last=one if kind=="single_price" else two;terminal+=last[1].sum()
        fn.append(p.reshape(shape[0],4,5,shape[1],5).mean(axis=2).reshape(shape[0],-1))
    allp=np.concatenate(fn)
    if np.min(allp)<-1e-10 or np.max(allp)>1+1e-10:raise ArithmeticError("range")
    return np.rint(np.clip(allp,0.,1.)*255)/255,dict(mass_error=float(checks[0]),row_probability_error=float(checks[1]),
             minimum_entry_roundoff=float(checks[2]),mean_total_expected_hits=hit_total/num,
             final_refractory_or_absorbed_fraction=terminal/num)
