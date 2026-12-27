"""Only inputs x and the unnormalized first moments of active masses are observed."""
import numpy as np

H=.05;MU=-.5;SIG=.25;RATE=.5;DELAY=.1
D=SIG**2/2;K=2*D/H**2;DT=DELAY/8;L=2.;RESET=.2
LOW=-.45;HIGH=-.05;SPAN=HIGH-LOW;RELAX=1.5
KAPPA=((MU**2+2*RATE*SIG**2)**.5+MU)/SIG**2
Y=(np.arange(40)+.5)*H
Z=KAPPA*Y;SCALE=(KAPPA*L+np.expm1(-KAPPA*L))/(RATE*KAPPA)
CALL=(Z+np.expm1(-Z))/(RATE*KAPPA*SCALE)
PSI=np.exp(-Z)*(2-np.exp(-Z))
WAIT=np.exp(-RATE*(np.arange(8)+.5)*DT)
DELTA=np.exp(-RATE*DELAY);MISSING=-np.expm1(-RATE*DELAY)


class Refuse(Exception):pass


def require(condition):
    if not condition:raise Refuse()


def logit(v):
    require(np.all((v>0)&(v<1)))
    return np.log(v)-np.log1p(-v)


def deposit(b):
    z=(RESET-b)/H-.5
    j=np.floor(z).astype(int)
    require(np.all((j>=1)&(j<=37)))
    t=z-j
    w=np.column_stack(((1-t)**3,3*t**3-6*t**2+4,-3*t**3+3*t**2+3*t+1,t**3))/6
    x=np.zeros((8,40))
    x[np.arange(8)[:,None],j[:,None]+np.arange(-1,3)]=w/w.sum(1)[:,None]
    return x


def phase(b,p,age):
    z=KAPPA*(RESET-b)
    h=np.exp(-z)
    reset=h*(2-h)
    amp=MISSING/(1-DELTA*reset)
    iv=(b+SIG**2*KAPPA/(2*RATE))/RATE
    val=iv+(z+np.expm1(-z))/(RATE*KAPPA)
    call=p@CALL+((age@WAIT)*val-iv*age.sum(1))/SCALE
    risk=amp*(p@PSI+(age@WAIT)*reset)
    return call,risk


def rows(x,m,diagnostic=False):
    require(x.shape==(len(x),5)and m.shape==(len(x)+1,8)and np.isfinite(m).all())
    b=RESET-m[0]
    first=logit((b-LOW)/SPAN)
    p=deposit(b)
    age=np.zeros((8,8))
    escape=np.zeros(8)
    design=[];response=[]
    check=[]
    for t in range(len(x)):
        call,risk=phase(b,p,age)
        release=age[:,0]
        esc=DT*K*p[:,-1]
        events=DT*K*p[:,0]
        a=p[:,1:-1].sum(1)+.5*(p[:,0]+p[:,-1])
        require(np.min(a+release)>0.)
        motion=(DT*MU*a+release*(RESET-b)-(m[t+1]-m[t]+L*esc))/(a+release)
        v=motion/DT
        target=b+v/RELAX
        y=logit((target-LOW)/SPAN)
        norm=2*(b-LOW)/SPAN-1
        common=np.column_stack((np.ones(8),-call,risk,norm))
        design.append((common,norm))
        response.append(y)
        left=(D/H**2-(MU-v)/(2*H))[:,None]
        right=(D/H**2+(MU-v)/(2*H))[:,None]
        new=(1-DT*K)*p
        new[:,0]=p[:,0]*(1-DT*(K+right[:,0]))
        new[:,-1]=p[:,-1]*(1-DT*(K+left[:,0]))
        new[:,1:]+=DT*right*p[:,:-1]
        new[:,:-1]+=DT*left*p[:,1:]
        b=b+motion
        new+=release[:,None]*deposit(b)
        age=np.column_stack((age[:,1:],events))
        p=new
        escape=escape+esc
        require(np.max(abs(p.sum(1)+age.sum(1)+escape-1))<1.e-9 and np.min(p)>=-2.e-14)
        if diagnostic:check.append(np.r_[b,events,y,v,np.column_stack((call,risk)).ravel(),escape])
    return first,(np.stack([q[0]for q in design]),np.stack([q[1]for q in design]),
                  x,np.stack(response)),np.asarray(check)


def coordinates(c):
    prefix=list(range(5*c,5*c+5))if c<4 else list(range(52+4*(c-4),56+4*(c-4)))
    return prefix+[20+c,28+2*c,29+2*c,44+c]


def recover(inputs,signals):
    first=[];info=[]
    for x,m in zip(inputs,signals,strict=True):
        a,b,_=rows(x,m)
        first.append(a)
        info.append(b)
    common,norm,x,y=[np.concatenate(t)for t in zip(*info,strict=True)]
    theta=np.zeros(76)
    theta[68:]=np.mean(first,axis=0)
    condition=[];residual=[]
    for c in range(8):
        A=np.column_stack(((x if c<4 else norm[:,:4]),common[:,c]))
        scale=np.linalg.norm(A,axis=0)
        require(np.min(scale)>0)
        sol,_,rank,s=np.linalg.lstsq(A/scale,y[:,c],rcond=None)
        require(rank==A.shape[1])
        values=sol/scale
        condition.append(float(s[0]/s[-1]))
        residual.append(float(np.max(abs(A@values-y[:,c]))))
        require(min(values[-3:-1])>0 and max(values[-3:-1])<100.)
        values[-3:-1]=np.log(np.expm1(values[-3:-1]))
        theta[coordinates(c)]=values
    require(np.all(np.isfinite(theta)))
    return theta,dict(peak_residual=max(residual),max_condition=max(condition),
             lower_condition=max(condition[:4]),upper_condition=max(condition[4:]))
