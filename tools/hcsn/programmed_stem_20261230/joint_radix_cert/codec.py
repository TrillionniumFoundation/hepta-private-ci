from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"joint_export"),str(E/"joint_portable"),str(E.parent/"work"/"np")]

def check(ok,message="invariant"):
    if not ok:raise ValueError(message)

def dependencies():
    for line in (D/"DEP.sha256").read_text().splitlines():
        pin,name=line.split()
        check(hashlib.sha256((D/name).read_bytes()).hexdigest()==pin,"dependency")

dependencies()
import numpy as np
import kernels,arithmetic
check(Path(kernels.__file__).resolve()==E/"joint_portable/kernels.py")
check(Path(arithmetic.__file__).resolve()==E/"joint_export/arithmetic.py")
F=np.float32
X=np.array([1,-1],dtype=F)
def hazard(x):
    u=.825-x
    y=u.clip(min=0)
    r=np.exp(-y)
    f=np.where(u>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(u,0)))
    return .5+f

LAM=hazard(X)
EQ=.5/LAM
SPAN=EQ[1]-EQ[0]
QUANTUM=F(2**-17)
MASK=np.arange(8,dtype='u1')

class Profile:
    def __init__(self,key):
        check(key in ("sty","three","clip","robust","robust3"))
        self.key=key
        self.robust=key.startswith("robust")
        self.steps=3 if key in ("three","robust3") else 1
        self.log=-np.log(F(7/16)) if self.robust else np.log(F(3))
        self.t=self.times(0)
    def times(self,offset):
        times=(self.log+np.asarray(offset,dtype=F)*QUANTUM)/LAM/F(self.steps)
        if self.key=="clip":times=times.clip(max=F(1))
        check(times.dtype==F and np.isfinite(times).all() and times.min()>0)
        return times
    def write(self,b,a,bits,jitter=None):
        x=X[bits]
        dt=self.t[bits] if jitter is None else self.times(jitter)[np.arange(len(bits)),bits]
        for _ in range(self.steps):
            b,a=arithmetic.step(x,dt,b,a)
        return b,a
    def decode(self,a,h):
        check(0<=h<=24 and a.dtype==F)
        z=(a-EQ[0])/SPAN
        key=np.zeros(a.shape,dtype='u4')
        for _ in range(h):
            bit=z>.5
            key=2*key+bit
            digit=bit.astype(F)
            if self.robust:z=(z-F(9/16)*digit)/F(7/16)
            else:z=3*z-2*digit
        check(z.dtype==F)
        return key
    def measure(self):
        bits=np.arange(2)
        b,a=self.write(np.full(2,.5,F),np.full(2,.5,F),bits)
        check(b.dtype==F and a.dtype==F)
        return dict(eq=EQ.tolist(),lam=LAM.tolist(),steps=self.steps,t=self.t.tolist(),
            hazard=(LAM.astype('f8')*self.t*self.steps).tolist(),
            first_b=b.tolist(),first_a=a.tolist())

class Phases:
    """Newest byte is first. The scheduler freezes every unselected phase."""
    def __init__(self,phases=1,width=8,key="sty",copies=1):
        check(isinstance(phases,int) and phases>0 and isinstance(width,int) and 1<=width<=24)
        check(copies in (1,3))
        self.w=width
        self.p=phases
        self.c=copies
        self.profile=Profile(key)
        self.a=np.full((phases,copies,8),.5,F)
        self.b=self.a.copy()
        self.pos=0
        self.valid=0
    def push(self,byte):
        check(type(byte) is int and 0<=byte<=255,"byte")
        j=self.pos
        bits=np.broadcast_to((byte>>MASK)&1,(self.c,8))
        b,a=self.profile.write(self.b[j],self.a[j],bits)
        self.b[j]=b;self.a[j]=a
        self.pos=(j+1)%self.p
        self.valid=min(self.valid+1,self.w*self.p)
    def read(self,n):
        check(type(n) is int and 0<=n<=self.valid,"unavailable")
        if n==0:return b""
        d=(n+self.p-1)//self.p
        code=self.profile.decode(self.a,d)
        rec=(code[None]>>np.arange(d-1,-1,-1,dtype="u4")[:,None,None,None])&1
        bits=rec.sum(axis=2)>self.c//2
        data=np.packbits(bits,axis=-1,bitorder="little").reshape(d,self.p)
        order=(self.pos-1-np.arange(self.p))%self.p
        return data[:,order].ravel()[:n].tobytes()
    def bytes(self):
        return self.a.nbytes+self.b.nbytes

class Shift:
    def __init__(self,capacity,f32=False):
        self.reg=np.zeros((capacity,8),F) if f32 else bytearray(capacity)
        self.f32=f32
        self.valid=0
    def push(self,byte):
        check(type(byte) is int and 0<=byte<=255,"byte")
        self.reg[1:]=self.reg[:-1]
        self.reg[0]=((byte>>MASK)&1) if self.f32 else byte
        self.valid=min(self.valid+1,len(self.reg))
    def read(self,n):
        check(type(n) is int and 0<=n<=self.valid,"unavailable")
        return np.packbits(self.reg[:n].astype("u1"),axis=1,bitorder="little").tobytes() if self.f32 else bytes(self.reg[:n])
    def bytes(self):
        return self.reg.nbytes if self.f32 else len(self.reg)
