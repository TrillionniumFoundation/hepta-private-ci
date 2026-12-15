"""Independent dense primal and crosswalk to the prior frozen family."""
import math
import numpy as np
import reflected_channel_parameter_jvp_v2 as legacy

def dense_spline(grid,x):
    m=[]
    for z in grid:
        v=abs(z-x)
        if v>=1.5:m.append(0.)
        elif v>=.5:m.append(.5*(1.5-v)**2)
        else:m.append(.75-v*v)
    return np.array(m)


def reference(g,p,s,drive):
    D,r,c,L,a,d,tau,beta,wb,wc,wn,wj=p
    pi=dense_spline(np.arange(1,g.m+1),d/g.dt)
    discount=np.exp(-r*g.times)
    equiv=pi@discount
    k=math.sqrt(r/D)
    def wall(z):return g.ell+(g.upper-g.ell)/(1+math.exp(-z))
    state=[s]
    obs=[]
    for time in range(len(drive)+1):
        old=state[-1]
        b=wall(old[-2])
        Z=L-b
        sites=np.r_[b+g.centers*Z,b,a]
        # Explicit exponentials for the continuum resolvents.
        u=((sites-c)+(np.exp(-k*(sites-b))-np.exp(-k*(L-sites)))/(k*(1+np.exp(-k*Z))))/r
        h=(np.exp(k*(L-sites))+np.exp(-k*(L-sites)))/(math.exp(k*Z)+math.exp(-k*Z))
        fullU=np.r_[u[:-2],discount*u[-1]]
        fullh=np.r_[h[:-2],discount*h[-1]]
        hbar=old[:-2]@fullh
        C=old[:-2]@(fullU-u[-2])
        N=hbar/(1-equiv*h[-1])
        obs.append([b,old[-1],old[:-2]@fullU,C,hbar,N,equiv*u[-1]-u[-2]])
        if time==len(drive):break
        qnext=old[-2]+g.dt*(drive[time]+beta+wb*b+wc*C+wn*N+wj*old[-1]-b)/tau
        b1=wall(qnext)
        z=L-(b1+b)/2
        rate=D*(g.n/z)**2
        Q=np.zeros((g.n,g.n))
        Q[0,0]=-2*rate
        for j in range(1,g.n):
            u=-(1.-j/g.n)*(b1-b)/g.dt/z
            pe=u*g.n/rate
            fr=rate*(-pe)/math.expm1(-pe) if pe else rate
            fl=rate*pe/math.expm1(pe) if pe else rate
            Q[j,j-1]+=fr
            Q[j-1,j-1]-=fr
            Q[j-1,j]+=fl
            Q[j,j]-=fl
        reset=dense_spline(np.arange(g.n)+.5,g.n*(a-(b+b1)/2)/z)
        u=np.linalg.solve(np.eye(g.n)-g.dt*Q,old[:g.n]+old[g.n]*reset)
        flux=2*rate*u[0]
        delay=np.r_[old[g.n+1:-2],0.]+pi*flux*g.dt
        state.append(np.r_[u,delay,qnext,flux])
    return np.array(state),np.array(obs)


def legacy_tables(g,p,b):
    D,r,c,L,a,d=p[:6]
    m=np.arange(1,g.m+1)
    pi=dense_spline(m,d/g.dt)
    off=d/g.dt-m
    dp=np.where(abs(off)<.5,-2*off,-np.sign(off)*np.maximum(1.5-abs(off),0))/g.dt
    discounts=np.exp(-r*g.times)
    eta=pi@discounts
    dh=-math.log(eta)/r
    pull=np.eye(7)
    pull[5,5]=-(dp@discounts)/(r*eta)
    pull[5,1]=(pi@(discounts*g.times))/(r*eta)-dh/r
    cfg=legacy.Parameters(D,r,c,L,a,dh)
    v=legacy.evaluate(b,cfg,reference_x=g.centers)
    msk=g.times<=dh
    ag=legacy.evaluate_age(b,cfg,remaining_time=g.times[msk])
    reset=legacy.evaluate(b,cfg,physical_y=np.array(a))
    vals=[]
    ders=[]
    for ch in ('U','C','h','N'):
        label='U' if ch=='C' else ch
        u=reset[label]
        du=reset['jacobian'][label][:7]@pull
        du[4]+=reset['dinput'][label]
        age=discounts*u
        dage=discounts[:,None]*du
        dage[:,1]-=g.times*age
        if ch=='C':
            age-=reset['U_at_b']
            dage-=reset['jacobian']['U_at_b'][:7]@pull
        age[msk]=ag[ch]
        dage[msk]=ag['jacobian'][ch][:,:7]@pull
        vals.append(np.r_[v[ch],age])
        ders.append(np.vstack((v['jacobian'][ch][:,:7]@pull,dage)))
    return np.stack(vals,axis=1),np.stack(ders,axis=1),v['K'][0],v['jacobian']['K'][0,:7]@pull

