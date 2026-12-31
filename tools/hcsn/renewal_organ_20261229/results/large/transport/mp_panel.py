"""Independent-address hard edits and history-uniform signed margins. No application table."""
import math
import numpy as np

D=math.exp(-.75)
A=D*D
B=math.exp(-.5)
G=(D-A)/4
C=(1-B)*2/3
P=11/24
D0=(1-D)*P
R0=D*P-G*C/((1-D)*(1-A))
def kernel(k):return G*(D**k-(B-A)*(D**k-A**k)/(D-A))
K1=kernel(1)
K2=kernel(2)+B*K1
K3=kernel(3)+B*K2
RMAX=R0+C*(K1+K2)
LOW=.24183199665
HIGH=.17825196202
LOSS=.00430
L=4096
M=2048
Q=45
SCALE=1<<(Q+12+11)

def stop(valid,msg):
    if not valid:raise ValueError(msg)

def threshold(margin=.05):
    stop(type(margin)in(int,float) and math.isfinite(margin) and margin>0,'positive margin')
    k=math.ceil(L*(HIGH+(margin+LOSS)/3)/LOW)
    stop(1<=k<=L,'requested margin outside certificate')
    return k

def binary_goals(x):
    u=np.asarray(x)
    stop(u.dtype.kind in 'ifu' and u.shape==(512,16) and np.all((u==1)|(u==-1)),'signs')
    return u.astype('i8')

def fixed_basis(u):
    a=np.asarray(u)
    stop(a.dtype==np.float64 and a.ndim==2 and a.shape[1]==512 and len(a) in (1024,2048,2560)
         and np.all(abs(a)<=1.415/math.sqrt(len(a))),'DCT domain')
    return np.rint(np.ldexp(a,Q)).astype('i8')

def full(u,k):
    """Real-coordinate reference compiled in F64 and stored in F32."""
    return ((k.T.astype('f8')@u.T)/(L*M)).astype('f4')

def select(k,requests,protect=(),*,margin=.05,max_norm=None):
    """Return a coefficient-box projection. Protection here is coordinate identity."""
    k=np.asarray(k)
    stop(k.dtype==np.int64 and k.shape==(512,16) and np.all((k>=-L)&(k<=L)),'base')
    i=threshold(margin)
    lock=set(protect)
    memo={}
    y=k.copy()
    for row,col,label in requests:
        stop(type(row)is int and 0<=row<512 and type(col)is int and 0<=col<16,'address')
        stop(type(label)is int and label in (-1,1),'real sign')
        index=(row,col)
        stop(memo.setdefault(index,label)==label,'contradiction')
        if y[index]*label<i:
            stop(index not in lock,'protected coordinate')
            y[index]=label*i
    stop(np.all(abs(y)>=i),'unresolved signed coefficient')
    size=float(np.linalg.norm(y-k)/(L*M))
    if max_norm is not None:stop(size<=max_norm,'coordinate budget')
    return y,size

def forward(p):
    p=np.asarray(p)
    stop(p.dtype==np.int64,'shadow dtype')
    return np.ldexp(p.astype(float),-(Q+12+11)).astype('f4')

def canonical(u,k,shadow):
    """Resolve only near-boundary cells with the same deterministic left-to-right sum as scan."""
    t=np.ldexp(shadow.astype(float),-(Q+12+11))
    f=t.astype('f4')
    up=np.nextafter(f,np.float32(np.inf)).astype(float)
    down=np.nextafter(f,np.float32(-np.inf)).astype(float)
    lo=(f.astype(float)+down)*.5
    hi=(f.astype(float)+up)*.5
    close=np.minimum(hi-t,t-lo)<=4e-14
    r,j=np.nonzero(close)
    for base in range(0,len(r),256):
        rr=r[base:base+256];jj=j[base:base+256]
        part=k[:,rr].T.astype(float)*u[jj]
        f[rr,jj]=(np.cumsum(part,axis=1)[:,-1]/(L*M)).astype('f4')
    return f,len(r)

def scan(u,k):
    x=np.empty((16,len(u)),'f4')
    for i in range(16):
        for lo in range(0,len(u),128):
            part=k[:,i].astype(float)*u[lo:lo+128]
            x[i,lo:lo+128]=np.cumsum(part,axis=1)[:,-1]/(L*M)
    return x

class Panel:
    """One 512x16 field, immutable DCT basis supplied by caller. No hidden observer state."""
    def __init__(self,u,signs):
        self.fixed=fixed_basis(u)
        self.u=u
        self.coeff=L*binary_goals(signs)
        self.shadow=self.coeff.T@self.fixed.T
        self.version=0

    def commit(self,base,requests,protect=(),*,margin=.05,max_norm=None):
        stop(type(base)is int and base==self.version,'stale local version')
        y,cost=select(self.coeff,requests,protect,margin=margin,max_norm=max_norm)
        delta=y-self.coeff
        r,c=np.nonzero(delta)
        for j,i in zip(r,c):
            self.shadow[i]+=delta[j,i]*self.fixed[:,j]
        before=[(int(j),int(i),int(self.coeff[j,i])) for j,i in zip(r,c)]
        self.coeff=y
        self.version+=1
        return cost,(self.version,tuple(before))

    def undo(self,receipt):
        """Trusted immediately preceding receipt only. Version advances to forbid stale commits."""
        v,log=receipt
        stop(v==self.version,'stale local undo')
        for j,i,k0 in log:
            self.shadow[i]+=(k0-self.coeff[j,i])*self.fixed[:,j]
            self.coeff[j,i]=k0
        self.version+=1

    def emit(self,exact_scan=False):
        if exact_scan:return canonical(self.u,self.coeff,self.shadow)
        return forward(self.shadow)

def track(ids,n=512):
    """Saturated limits of 512 pulse lanes and one reference."""
    b=np.full(n+1,.5);r=b.copy()
    for j in ids:
        old=b[j];ready=r[j]
        b=D*b+(1-D)*(31/48)+G*(r-1/3)
        r=A*r+(1-A)/3
        b[j]=D*old+(1-D)*(3/16)
        r[j]=B*ready+1-B
        yield 3*(b[-1]-b[:-1])

def gate(row,shadow,coeff,margin=.05):
    """Per-row drift check against the canonical dyadic anchor; reissue this row if needed."""
    v=np.asarray(row);s=np.asarray(shadow);k=np.asarray(coeff)
    stop(v.dtype==np.float32 and s.dtype==np.int64 and s.shape==v.shape and
         v.shape in ((1024,),(2048,),(2560,)),'materialized row')
    stop(k.dtype==np.int64 and k.shape==(512,) and np.all((k>=-L)&(k<=L)) and
         int(np.min(abs(k)))>=threshold(margin),'uncertified coefficients')
    y=forward(s)
    slack=3*(LOW*int(np.min(abs(k)))/L-HIGH)-LOSS-margin
    norm=float(np.linalg.norm(v.astype('f8')-y.astype('f8')))
    if math.isfinite(norm) and 3000.01*norm+1e-10<=slack:
        return v,False
    return y,True
