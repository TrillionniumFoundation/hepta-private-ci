"""Outward integer verification on the *stored* W1 values and clean inputs."""
from pairs import np,check,NET
from fractions import Fraction as F

def dyad(a):
    terms=[float(y).as_integer_ratio() for y in a.flat]
    den=max(v for u,v in terms)
    return np.array([u*(den//v) for u,v in terms],dtype=object).reshape(a.shape),den

S=1<<60

def interval(x,d):
    """Return L,U with L <= S*tanh(x/d) <= U by alternating series."""
    check(d>0 and abs(x)<=64*d,'range')
    lo=abs(x)*S//(64*d)
    hi=-(-abs(x)*S//(64*d))
    tl=tu=L=U=S
    for k in range(1,18):
        tl,tu=tl*lo//(S*k),-(-tu*hi//(S*k))
        if k%2:
            L-=tu
            if k<17:
                U-=tl
        else:
            L+=tl
            U+=tu
    check(0<L<=U,'exp interval')
    for _ in range(7):
        L,U=L*L//S,-(-U*U//S)
    a,b=((S-U)*S)//(S+U),-(-((S-L)*S)//(S+L))
    return (a,b) if x>=0 else (-b,-a)

def strict(data,j,new):
    # First layer for both stored matrices on identical exact clean coordinates.
    w0,den=dyad(np.hstack((NET['w1'],NET['b1'][:,None])))
    wn,dn=dyad(new)
    u,du=dyad(np.hstack((NET['w2'],NET['b2'][:,None])))
    x,dx=dyad(np.column_stack((data['x'],np.ones(len(data['x'])))))
    z=x@w0.T
    dif=x[:,j]@(wn[:,j]*den-w0[:,j]*dn).T
    dr=den*dn*dx*du
    shift=abs(dif)@abs(u[:,:-1].T)
    wpos=np.maximum(u,0).T
    wneg=np.minimum(u,0).T
    acts=np.argmax(np.where(data['mask'],data['q'],-np.inf),axis=1)
    best=None
    for row,ch,a,r in zip(z,data['mask'],acts,shift,strict=True):
        bounds=[interval(v,den*dx) for v in row]+[(S,S)]
        lo,hi=map(lambda z:np.array(z,dtype=object),zip(*bounds))
        b=lo@wpos+hi@wneg
        t=hi@wpos+lo@wneg
        # E6 terminal score 2*sigmoid(logit)-1 = tanh(logit/2).
        g=S*du
        check(-700*g<b[3]<=t[3]<700*g,'logit clipping')
        pl=interval(b[3],2*g)[0]*du
        pu=interval(t[3],2*g)[1]*du
        lower=[0,*b[:3],-pu,pl]
        upper=[0,*t[:3],-pl,pu]
        radius=[0,2*r[0],2*r[1],2*r[2],r[3],r[3]]
        for k in range(6):
            if k!=a and ch[k]:
                slack=(lower[a]-upper[k])*2*dr-g*(radius[a]+radius[k])
                check(slack>0,'exact action margin')
                if best is None or slack<best:
                    best=slack
    return int(F(best,2*dr*g)*10**12)
