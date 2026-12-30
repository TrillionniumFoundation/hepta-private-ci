"""Two independent 4-bit locations on one HCSN response, CPU formula compiler."""
import sys,json,math,hashlib,time
from pathlib import Path
from functools import lru_cache
import os
os.environ.update(CUDA_VISIBLE_DEVICES='',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
C=np.float32(3/16)
HS,HL,M=16,48,16
ZERO=(0,0,0,0)
# state = short (value, age), long (value, age); value 1..16, zero absent.
def clean(s,i,l,j):
    return (s,i,l,j) if s and i<=HS and l and j<=HL else (
        (s,i,0,0)if s and i<=HS else (0,0,l,j)if l and j<=HL else ZERO)
def advance(x,dt):
    s,i,l,j=x
    return clean(s,i+dt,l,j+dt)
def edit(x,side,value):
    s,i,l,j=x
    if side==0:return clean(value,0,l,j)
    if side==1:return clean(s,i,value,0)
    raise ValueError('side')
def book():
    a=[(s,i,0,0)for i in range(HS+1)for s in range(1,M+1)]
    for l in range(1,M+1):
        a.append((0,0,l,0))
        a.extend((s,i,l,0)for i in range(HS+1)for s in range(1,M+1))
        a.extend((s,0,l,j)for j in range(1,HL+1)for s in range(M+1))
    assert len(a)==len(set(a))==17696
    return a
CODE=book()
SIZE=len(CODE)

RAD=np.array([4,4,6,6,6,6,6,6,6,6,8,8,8,8,8],dtype='f4')/np.float32(8)
DT=np.float32(15e-6)
RESET_TICKS=30
GROUP=np.array([0 if not l else (l-1)*(HL+1)+1+j for s,i,l,j in CODE],dtype='i8')
ADDR=np.arange(SIZE)+3*GROUP
def control(key):
    z=np.zeros((1,32),dtype='f4')
    z[0,14]=1
    if key=='reset':
        z[0,15:25]=1;z[0,25:30]=np.array([0,1,1,5,6])/8;z[0,31]=.125
    elif key=='idle':z[0,15:30]=RAD;z[0,31]=-1
    else:raise ValueError(key)
    return z
def symbol(ids):
    i=np.array(ids,dtype='i8').reshape(-1)
    z=np.zeros((len(i),32),dtype='f4')
    z[:,14]=z[:,30]=1
    z[:,15:30]=((2*((i[:,None]>>np.arange(15))&1)-1)*RAD)
    return z
def norm(z,width):
    assert np.all((z*z).sum(-1)==12)
    y=z*np.float32(math.sqrt(width)/8)
    return y/np.sqrt((y*y).sum(-1,keepdims=True)/width+np.float32(1e-6))
def weights(f,step=DT):
    d=np.zeros(32,dtype='f4');t=np.zeros(32,dtype='f4')
    d[30]=64/float(f)
    t[15:30]=float(step)*2.**np.arange(15)/(2*RAD.astype(float)*float(f))
    t[30]=float(step)*(2**15-1)/(2*float(f))
    t[31]=128/float(f)
    return d,t
def local(d,t):
    # Original channel limits at the two saturated drives, plus exact FP32 hit on the low side.
    dt=np.float32(.05)+np.float32(.95)/(1+np.exp(np.minimum(-t,88)))
    y=np.maximum(np.float32(.825)-d,0)
    hit=np.where(d>0,np.float32(1),(.625+.5*y)*np.exp(-2*y)).astype('f4')
    lam=.5+hit
    eq=.5/lam
    steady=np.where(d>0,(9+4*eq*hit)/16,(3+4*eq*hit)/16)
    db,da=np.exp(-.75*dt),np.exp(-lam*dt)
    gap=(lam-.75)*dt
    tail=np.where(gap>=0,db,da)*(-np.expm1(-abs(gap))/abs(gap))
    g=.75*.25*hit*dt*tail
    rb=-np.expm1(-.75*dt)*steady-g*eq
    ra=-np.expm1(-lam*dt)*eq
    return db,g,rb,da,ra
def maps(width,addr=ADDR,step=DT):
    z=norm(np.vstack((control('reset'),control('idle'),symbol(addr))),width)
    d,t=weights(z[0,14],step)
    f=z@d-32
    assert np.max(abs(abs(f)-32))<1e-4
    return local(f,z@t)
def one(x,m):
    b,r=x
    d,g,c,a,h=m
    return d*b+g*r+c,a*r+h
def initial(mats):
    prep,idle,base=(tuple(x[j]for x in mats)for j in range(3))
    pair=np.array([[0,1.001],[0,1.001]],dtype='f4')
    for _ in range(RESET_TICKS):pair=one(pair,prep)
    b,r=pair
    base1=one(pair,base)
    raw=tuple(x[2:,None]for x in mats)
    return pair,one(base1,raw),idle
PINS={'model.py':'3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3',
      'config.py':'82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e'}

def load(root):
    for n,h in PINS.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h
    sys.path.insert(0,str(root))
    import config,model
    assert Path(model.__file__).resolve()==root/'model.py'
    cfg=config.HCSNConfig()
    assert (cfg.dt_min,cfg.dt_max,cfg.rms_eps,cfg.scan_mode)==(.05,1.,1e-6,'sequential')
    return model
def torch_maps(model,width,addr=ADDR,step=DT,physical=False):
    import torch
    z=torch.from_numpy(np.vstack((control('reset'),control('idle'),symbol(addr))))
    x=z*torch.tensor(math.sqrt(width)/8,dtype=torch.float32)
    x=x*torch.rsqrt(x.square().sum(-1,keepdim=True)/width+1e-6)
    d,t=weights(float(x[0,14]),step)
    dd=x@torch.from_numpy(d)-32
    tt=x@torch.from_numpy(t)
    if physical:return dd,tt
    f=model.affine_coefficients(dd,tt,.05,1.)
    return tuple(f[k].numpy()for k in ('db','g','rb','da','ra'))
GROUP_START=np.flatnonzero(np.r_[True,np.diff(GROUP)!=0])
GROUP_END=np.r_[GROUP_START[1:]-1,SIZE-1]
NUMS=(1+M*(HS+1))*(1+M*(HL+1))
BOX=np.float32(1.001)
def encode(x):
    s,i,l,j=x
    assert 0<=s<=M and 0<=l<=M and 0<=i<=HS and 0<=j<=HL
    assert x==clean(*x) and (i==0 or j==0)
    if l==0:return i*M+s-1 if s else -1
    base=M*(HS+1)+(l-1)*(1+M*(HS+1)+HL*(M+1))
    if j==0:return base+(M*i+s if s else 0)
    return base+1+M*(HS+1)+(j-1)*(M+1)+s
def unpack(k):
    if k<0:return ZERO
    g=M*(HS+1);span=1+g+HL*(M+1)
    if k<g:return (k%M+1,k//M,0,0)
    l,u=divmod(k-g,span)
    l+=1
    if u==0:return (0,0,l,0)
    if u<=g:return ((u-1)%M+1,(u-1)//M,l,0)
    j,s=divmod(u-1-g,M+1)
    return s,0,l,j+1
def rank(a):
    s,i,l,j=a.T.astype('i8')
    return np.where(s,1+(s-1)*(HS+1)+i,0)*(1+M*(HL+1))+np.where(l,1+(l-1)*(HL+1)+j,0)
def unrank(ids):
    x,y=np.divmod(np.asarray(ids),1+M*(HL+1))
    def u(v,k):
        a,b=np.divmod(v-1,k)
        return a+1,np.where(v,b,0)
    return np.stack((*u(x,HS+1),*u(y,HL+1)),axis=1)
def aged(a,n):
    s,i,l,j=a.T
    gs=(s>0)&(i+n<=HS);gl=(l>0)&(j+n<=HL)
    return np.column_stack((gs*s,gs*(i+n),gl*l,gl*(j+n)))
def h(b):return np.float32(6)*(b-np.float32(.375))
def mapping(mats):
    # This is an executable decoder from current h alone; no timestamp is supplied.
    reset,pair,idle=initial(mats)
    y,ready=pair
    assert max(map(float,(reset[0][1],reset[1][1])))<=BOX
    lo=np.array([x.min()for x in mats]);assert (lo>=0).all()
    d,g,c,a,r=mats
    assert ((d*BOX+g*BOX+c)<=BOX).all() and ((a*BOX+r)<=BOX).all()
    code=np.array(CODE,dtype='i8')
    details=[];seen=np.zeros(NUMS,dtype=bool)
    bands=[];prior=None
    gaps=[]
    base=np.array(y[:,0],copy=True)
    for n in range(HL+1):
        # Lower and upper f32 b endpoints with a fresh [0,BOX] ready enclosure.
        m=h(y)
        short=n<=HS
        if short:
            low=m[:,0];high=m[:,1]
            ids=np.arange(SIZE)
        else:
            low=np.minimum.reduceat(m[:,0],GROUP_START)
            high=np.maximum.reduceat(m[:,1],GROUP_START)
            ids=GROUP_START
        diff=low[1:]-high[:-1]
        assert (diff>0).all(),(n,np.nonzero(diff<=0)[0][:8])
        if prior is not None:gaps.append(float(prior-high[-1]))
        prior=low[0]
        z=aged(code,n)
        assert np.array_equal(z if short else z[GROUP_START][GROUP],z)
        seen[rank(z)]=True
        # Decode every interval endpoint independently.
        chosen=np.searchsorted(low,m,side='right')-1
        assert (chosen>=0).all()
        for k in range(2):
            assert np.array_equal(z[ids[chosen[:,k]]],z)
        bands.append((low.copy(),high.copy()))
        details.append(dict(age=n,groups=len(low),minimum=float(diff.min()),minimum_b=float(y[0,0]),
                           maximum_b=float(y[-1,1]),float_ties=int((np.diff(m[:,0])<=0).sum())))
        y,_=one((y,np.asarray([0,BOX],dtype='f4')),idle)
    unseen=~seen
    assert not unseen.any()
    end=max(float(y[:,1].max()),float(reset[0][-1]))
    nextb,_=one((np.float32(end),BOX),idle)
    assert nextb<=end and h(np.float32(end))<prior and min(gaps)>0
    out=dict(ends=details,distinct=int(seen.sum()),pairs=SIZE*(HL+1),gap=min(gaps),
             short=min(z['minimum']for z in details[:HS+1]),late=min(z['minimum']for z in details[HS+1:]),
             expiry_gap=float(prior-h(np.float32(end))),
             table_bytes=sum(a.nbytes+b.nbytes for a,b in bands),base_bytes=base.nbytes,
             idle=[float(a)for a in idle])
    return bands,base,out

class Store:
    def __init__(self,mats,compact=False):
        self.maps=mats
        self.bands,_,self.report=mapping(mats)
        self.bounds=np.asarray([-t[0][0]for t in self.bands])
        if compact:
            self.origin=initial(mats)[1][0]
            self.limit=tuple(x[1]for x in mats)
            self.bands=None
        self.reset()
    def tick(self,index,n=1):
        m=tuple(row[index]for row in self.maps)
        state=self.state
        for _ in range(n):state=one(state,m)
        self.state=state
    def reset(self):
        self.state=(np.float32(.5),np.float32(.5))
        self.tick(0,RESET_TICKS)
    def read(self):return self.decode(h(self.state[0]))
    def decode(self,amp):
        if not np.isfinite(amp):raise ValueError("finite response required")
        age=int(np.searchsorted(self.bounds,-amp,'left'))
        if age>HL:return ZERO
        if self.bands is None:
            first=age<=HS
            def probe(i):
                d,g,c,_,_=self.limit
                b=self.origin[i,0]
                for _ in range(age):b=d*b+c
                return h(b)
            lo=0;end=SIZE if first else len(GROUP_START)
            while lo<end:
                mid=(lo+end)//2
                if probe(mid if first else GROUP_START[mid])<=amp:lo=mid+1
                else:end=mid
            i=lo-1
            if i<0:raise ValueError('unrecognized')
            left=i if first else GROUP_START[i]
            right=i if first else GROUP_END[i]
            y=self.origin[right,1]
            d,g,c,_,_=self.limit
            for _ in range(age):y=d*y+g*BOX+c
            if amp>h(y):raise ValueError('unrecognized')
            return advance(unpack(int(left)),age)
        low,high=self.bands[age]
        i=int(np.searchsorted(low,amp,'right'))-1
        if i<0 or amp>high[i]:raise ValueError('off the certified intervals')
        if age>HS:i=int(GROUP_START[i])
        return advance(unpack(i),age)
    def operate(self,gap,side=None,value=0,denied=False):
        """Advance once, then apply a single affirmative edit. Zero clears one location."""
        if side is not None and (side not in (0,1)or type(value)is not int or not 0<=value<=M):raise ValueError("command")
        if not isinstance(gap,int)or gap<0:raise ValueError('gap')
        self.tick(1,min(gap,HL+1))
        if side is not None and not denied:
            current=self.read()
            y=edit(current,side,value)
            idx=encode(y)
            # Reuse the actual old b, ready. Reset via physical microsteps.
            self.tick(0,RESET_TICKS)
            if idx>=0:self.tick(2);self.tick(2+idx)
        return self.read()

def stream_for_pair(x):
    """Emit the normalized-input precursor controls for an immediate logical word."""
    i=encode(x)
    reset=np.repeat(control('reset'),RESET_TICKS,axis=0)
    if i<0:return reset
    return np.vstack((reset,symbol([0,int(ADDR[i])])))

def logical():
    assert all(encode(v)==k and unpack(k)==v for k,v in enumerate(CODE))
    all_ids=np.arange(NUMS,dtype='i8')
    original=unrank(all_ids)
    assert np.array_equal(rank(original),all_ids)
    # Prove every one-coordinate intervention can be emitted as an immediate word.
    eligible=np.zeros(NUMS,dtype=bool)
    eligible[0]=True;eligible[rank(np.array(CODE))]=True
    count=0
    for j in (0,2):
        for v in range(17):
            q=original.copy()
            q[:,j]=v;q[:,j+1]=0
            assert eligible[rank(q)].all()
            count+=len(q)
    return count
