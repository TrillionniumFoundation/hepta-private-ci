"""A single active V2 HCSN block with one programmable output row."""
import hashlib,json,math,sys
from pathlib import Path
from fractions import Fraction as F
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from stem import advance
def sha(buf):return hashlib.sha256(buf).hexdigest()
def locked():
    for name,h in json.loads((HERE/'LOCK.json').read_bytes()).items():
        assert sha((HERE/name).read_bytes())==h,name
locked()
CFG=json.loads((HERE/'params.json').read_bytes())
M=CFG['slots']
P=CFG['bits']
C=CFG['base']
CODES=((np.arange(M)[:,None]>>np.arange(P))&1)*2-1
HAM=np.asarray([(int(i)^int(j)).bit_count() for i in range(M) for j in range(M)]).reshape(M,M)

# F32 recurrence retained verbatim from tier_intent/run.py, pinned in ORIGIN.json.
def step(drive,dt,b,a):
    # NumPy F32 implementation of the current stable-gap model. No old source rewriting.
    z=.825-drive
    y=np.maximum(0,z)
    r=np.exp(-y)
    d=-np.expm1(-y)
    c=d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))+(640/3711)*(y*(r*r)*(r*r)-d)
    p=(1+3*y)*np.exp(-3*y)
    h=np.where(z>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(z,0)))
    lam=.5+h
    eq=.5/lam
    steady=(3*np.clip(c,0,1)+9*np.clip(p,0,1)+4*eq*h)/16
    db=np.exp(-.75*dt)
    da=np.exp(-lam*dt)
    gap=(lam-.75)*dt
    near=np.abs(gap)<1e-4
    u=np.where(near,gap,0)
    integral=dt*np.where(near,db*(1+u*(-.5+u*(1/6-u/24))),
                  np.where(gap>=0,db,da)*(-np.expm1(-np.abs(gap))/np.where(near,1,np.abs(gap))))
    g=.1875*h*integral
    return db*b+g*a+(-np.expm1(-.75*dt)*steady-g*eq),da*a+(-np.expm1(-lam*dt)*eq)



def hamming_kernel():
    g=[F(C,1+C)]+[F(1,1+C**(2*h-1)) for h in range(1,P+1)]
    def c(n,k):return math.comb(n,k) if 0<=k<=n else 0
    def transform(v):
        return [sum(v[h]*sum((-1)**r*c(t,r)*c(P-t,h-r) for r in range(h+1)) for h in range(P+1)) for t in range(P+1)]
    eig=transform(g)
    assert min(eig)>0
    inv=[v/M for v in transform([1/y for y in eig])]
    assert all(inv) and all(a*b==1 for a,b in zip(transform(inv),eig))
    return g,eig,inv
G,EIG,J=hamming_kernel()
def restrict(A):
    a,b=A[0,0],A[0,1]
    assert np.array_equal(np.where(np.eye(len(A),dtype=bool),a,b),A)
    assert a!=b and b!=0 and a+(len(A)-1)*b!=0
    return float(a),float(b)
def events(n):
    x=np.zeros((n,32))
    x[np.arange(n),np.arange(n)]=1
    q=np.zeros((M,32))
    q[:,20:27]=CODES
    return x,q
def signs(n,irregular=False):
    if irregular:
        return 2*np.random.Generator(np.random.PCG64(812631)).integers(0,2,(20,M),dtype=np.int8)[:n].astype(float)-1
    return np.asarray([[(-1)**((i+1)&j).bit_count() for j in range(M)] for i in range(n)],float)
def compile_layout(d,L,n,fp=np.float32,dt=.35):
    # Store only 27 occupied input axes and the first k active renewal cells.
    k=n*M
    assert (d,L) in [tuple(t[:2]) for t in CFG['tiers']] and 1<n<=20 and k<=d
    A=np.zeros((k,27),dtype=fp)
    A[np.arange(k),np.arange(k)//M]=CFG['drive']*math.sqrt(1/d+1e-6)
    H=np.zeros_like(A)
    H[:,20:27]=np.tile(CODES,(n,1))*math.log(C)*math.sqrt(7/d+1e-6)
    bias=np.full(k,-(P-1)*math.log(C),dtype=fp)
    time=np.full(k,math.log((dt-.05)/(1-dt)),dtype=fp)
    return A,H,bias,time,fp(1/math.sqrt(L))
def physical(layout,d,x,y,fp=np.float32,reset=False,gap=0):
    A,H,bias,time,scale=layout
    def norm(v):
        z=v[:,:27].astype(fp)
        return z/np.sqrt((z*z).sum(axis=1,keepdims=True)/fp(d)+fp(1e-6))
    dt=fp(.05)+fp(.95)/(1+np.exp(-time))
    assert np.all(dt==dt[0])
    if fp==np.float64:dt=float(dt[0])
    b=np.full((len(x),len(A)),.5,dtype=fp)
    a=b.copy()
    flow=step if fp==np.float32 else advance
    u,v=norm(x),norm(y)
    if not reset:b,a=flow(u@A.T,dt,b,a) if fp==np.float32 else flow(u@A.T,b,a,dt)
    assert not np.any(v@A.T)
    for _ in range(gap+1):
        z=np.zeros_like(b)
        b,a=flow(z,dt,b,a) if fp==np.float32 else flow(z,b,a,dt)
    boundary=6*(b-fp(.375))
    gate=1/(1+np.exp(-(v@H.T+bias)))
    assert boundary.dtype==gate.dtype==fp and np.isfinite(gate).all()
    return boundary,gate,scale
def factors(d,L,n,fp=np.float32,**kw):
    dt=kw.pop('dt',.35)
    B,Gt,s=physical(compile_layout(d,L,n,fp,dt),d,*events(n),fp,**kw)
    B0=B[:,::M]
    Q=Gt[:,:M]
    assert np.array_equal(B,np.repeat(B0,M,axis=1))
    assert np.array_equal(Gt,np.tile(Q,(1,n)))
    return B0,Q,s
def compiler(d,L,n,mode):
    if mode not in ('full','local'):raise ValueError(mode)
    U,_,_=factors(d,L,n,np.float64)
    a,b=restrict(U)
    inv=(np.eye(n)-b/(a+(n-1)*b))/(a-b)
    j=np.array(list(map(float,J)))[HAM] if mode=='full' else np.eye(M)/float(G[0])
    return np.sqrt(L)*inv,j
def assign(A,T,V):
    return ((A@T)@V.T).astype('<f4')
def compact(Fs,W):
    U,Q,s=Fs
    return s*((U@W)@Q.T)
def physical_score(Fs,W):
    U,Q,s=Fs
    n=len(U)
    gate=np.tile(Q,(1,n))
    return np.asarray([s*((gate*np.repeat(row,M))@W.reshape(-1)) for row in U])
def count_layout(d,L,n,W):
    layout=compile_layout(d,L,n)
    nnz=dict(input=27,drive=int(np.count_nonzero(layout[0])),gate=int(np.count_nonzero(layout[1])),
             gate_bias=len(layout[2]),time_bias=len(layout[3]),out=int(np.count_nonzero(W)),head=1)
    assert 11*W.size+28<=CFG['budget_stored'] and W.size<=CFG['budget_effective']
    return dict(nonzero=nnz,total=sum(nnz.values()),envelope=11*W.size+28,
        unused_input_axes_inside_lift=20-n,address_bits=math.ceil(math.log2(n)),
        active_states_f32_bytes=8*W.size,untied_output_f32_bytes=4*W.size,packed_sign_bytes=W.size//8)
def transaction(weights,A,targets,j):
    if targets.shape!=(len(A),) or not np.isin(targets,[-1,1]).all() or not 0<=j<M:
        raise ValueError('complete signed column required')
    old=weights[:,j].copy()
    weights[:,j]=(A@targets)/float(G[0])
    return j,old
def revert(weights,receipt):
    j,old=receipt
    weights[:,j]=old
def request(d,L,n,weights,source,query):
    """Physical two-event inference. No targets or side table supplied."""
    x=np.asarray(source)
    y=np.asarray(query)
    if x.shape!=(32,) or y.shape!=(32,) or not (np.isin(x[:n],[0,1]).all() and x[:n].sum()==1
           and np.all(x[n:]==0) and not np.any(y[:20]) and np.isin(y[20:27],[-1,1]).all() and not np.any(y[27:])):
        raise ValueError('one source followed by one bipolar word')
    if weights.shape!=(n,M) or weights.dtype!=np.float32 or not np.isfinite(weights).all():
        raise ValueError('weight layout')
    b,g,s=physical(compile_layout(d,L,n),d,x[None,:],y[None,:])
    return float(s*((b[0]*g[0])@weights.ravel()))
