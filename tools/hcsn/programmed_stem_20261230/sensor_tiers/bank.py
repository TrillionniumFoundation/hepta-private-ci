"""Directly specified sensor keys. No dataset and no learned readout in build()."""
import hashlib,json,math,sys,time
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_stem import direct as D
from hia_theta import ThetaMemory
from stem import advance
from digit_pipeline.pipeline import check,tag

SIZES={19:'0.1B',95:'0.5B',190:'1B'}
ROWS=(540,1080,90)
GROUP=8
SHAPE=(GROUP*sum(ROWS),384)


def halton(i,base):
    value=0.
    f=1.
    while i:
        i,r=divmod(i,base)
        f/=base
        value+=f*r
    return value


def parameters(i):
    if i==0:
        return np.zeros(8)
    return np.array([2*halton(i,b)-1 for b in (2,3,5,7,11,13,17,19)])


def warp(seq,t,u):
    # The derivative of this map is bounded below by 1-.40-.30.
    r=np.linspace(0.,1.,8)
    s=7*(r+t*.4*r*(1-r)+u*.3*np.sin(2*np.pi*r)/(2*np.pi))
    check(np.min(np.diff(s))>0)
    s=np.clip(s,0.,7.)
    k=np.minimum(6,np.floor(s).astype(int))
    return seq[:,k,:]+(s-k)[None,:,None]*(seq[:,k+1,:]-seq[:,k,:])


def pen_features(x):
    base=D.pen(x)
    p,q=x.transpose(2,0,1)
    vx,vy=base[:,:,2:4].transpose(2,0,1)
    accel=np.diff(base[:,:,2:4],axis=1,prepend=base[:,:1,2:4])
    extra=np.stack([p*q,.5*(p*p-q*q),vx*vy,.5*(vx*vx-vy*vy),
                    .5*(p*vy-q*vx),.5*(p*vx+q*vy),.5*accel[:,:,0],.5*accel[:,:,1]],2)
    base[:,:,8:]=.5*extra
    return base


def pen_program(a,x):
    p,q=warp(x,a[0],a[1]).transpose(2,0,1)
    u=p+.21*a[2]*q+.10*a[4]*(q**2-.5)+.055*a[6]*np.sin(np.pi*p)
    v=q+.13*a[3]*p+.08*a[5]*(p**2-.5)+.055*a[7]*np.sin(np.pi*q)
    w=np.stack([u,v],2)
    span=np.ptp(w,axis=1,keepdims=True)
    check(span.min()>1e-9)
    return pen_features(2*(w-w.min(1,keepdims=True))/span-1)


def optical_program(a,x):
    # Numeric block counts derived only from the authored strokes.
    y,z=np.mgrid[-3.5:4:1.,-3.5:4:1.]
    u=z*(1+.14*a[0])+.15*a[1]*y+.62*a[2]+3.5
    v=y*(1+.09*a[3])+.09*a[4]*z+.56*a[5]+3.5
    u=np.clip(u,-1,8)
    v=np.clip(v,-1,8)
    i,j=np.floor(v).astype(int),np.floor(u).astype(int)
    value=np.zeros(x.shape)
    for di in (0,1):
        for dj in (0,1):
            r,c=i+di,j+dj
            w=(1-abs(v-r))*(1-abs(u-c))*((r>=0)&(r<8)&(c>=0)&(c<8))
            value+=x[:,r.clip(0,7),c.clip(0,7)]*w
    value=16*(value.clip(0,16)/16)**(1+.24*a[6])
    return D.optical(np.clip(value*(1+.12*a[7]),0.,16.))


def voice_program(a,x):
    y=warp(x,a[0],a[1])
    # Smooth frequency tilt, small channel bias, and syllabic gain in the drive space.
    z=np.linspace(-1,1,15)
    y[:,:,:15]*=(1+.17*a[2]*z+.12*a[3]*np.cos(np.pi*z))
    y[:,:,0]+=.055*a[4]
    y[:,:,1]+=.045*a[5]
    y[:,:,2]+=.035*a[6]
    y[:,:,15]*=1+.3*a[7]
    return np.clip(y,-1.6,1.6)


def causal():
    mem=ThetaMemory(backend='f64')
    g=-np.expm1(-2*mem.rates)
    coeff=np.array([(g*(1-g)**j)@mem.weights for j in range(8)])
    matrix=np.zeros((8,8))
    for i in range(8):
        matrix[i,:i+1]=coeff[:i+1][::-1]
    return matrix


def kernel(x):
    check(x.shape[1:]==(8,16) and np.max(abs(x))<=1.6 and np.isfinite(x).all())
    b=np.full((len(x)*2,16),.375)
    a=np.ones_like(b)
    hist=[]
    for q in x.transpose(1,0,2):
        u=np.concatenate([q,-q])*.6
        b,a=advance(u,b,a,2.)
        h=b[:len(x)]-b[len(x):]
        r=a[len(x):]-a[:len(x)]
        hist.append(np.concatenate([h,r],1))
    data=np.stack(hist,1)
    diff=data[:,:,:16]
    theta=causal()@diff
    signal=diff.copy()
    signal[:,1:]-=math.exp(-1.5)*diff[:,:-1]
    raw=np.concatenate([4*signal,2*data[:,:,16:],3*theta],2).reshape(len(x),384)
    nr=np.linalg.norm(raw,axis=1,keepdims=True)
    check(nr.min()>1e-9)
    return (raw/nr).astype('<f4')


def basis():
    p,y=D.pen_cell.prototypes(False)
    g,z=D.rasterize(p,y)
    u,h=D.programs()['voice']
    check((len(y),len(z),len(h))==ROWS)
    order=[np.argsort(v,kind='stable') for v in (y,z,h)]
    raw=tuple(v[i] for v,i in zip((p,g,u),order,strict=True))
    labels=tuple(v[i].astype('i1') for v,i in zip((y,z,h),order,strict=True))
    return raw,labels


def shard(raw,index):
    check(0<=index<=189)
    params=[parameters(j) for j in range(index*GROUP,(index+1)*GROUP)]
    tables=[]
    checks=[]
    for x,fn in zip(raw,(pen_program,optical_program,voice_program),strict=True):
        batches=[]
        for j,v in enumerate(params):
            h=fn(v,x)
            w=kernel(h)
            if index in (0,18,94,189) and j in (0,7):
                ref=D.field(h,'full')
                error=float(np.max(abs(w-ref)))
                check(error<=2**-22)
                checks.append([j,error,int(np.count_nonzero(w!=ref))])
            batches.append(w)
        # Rows for each target class are contiguous within a modality.
        tables.append(np.stack(batches,axis=1).reshape(-1,384))
    out=np.vstack(tables)
    check(out.shape==SHAPE and np.isfinite(out).all() and np.max(abs(np.linalg.norm(out,axis=1)-1))<2e-6)
    return out,checks


def name(k):
    return 's%03d.f32'%k


def build(folder,n):
    check(n in (*SIZES,1))
    folder.mkdir(parents=True,exist_ok=True)
    raw,labels=basis()
    source=tag(Path(__file__).read_bytes())
    report=dict(source=source,shape=list(SHAPE),rows=list(ROWS),batch=GROUP,
                classes=[np.bincount(y).tolist() for y in labels],shards=[],tiers={})
    nz=0
    for i in range(n):
        w,test=shard(raw,i)
        b=w.tobytes()
        path=folder/name(i)
        if not path.exists():
            with path.open('xb') as f:
                f.write(b)
        check(path.read_bytes()==b)
        nz+=int(np.count_nonzero(w))
        report['shards'].append(dict(id=i,sha256=tag(b),reference=test))
        if i+1 in SIZES or n==1:
            report['tiers'][SIZES.get(i+1,'pilot')]=dict(scalars=w.size*(i+1),nonzero=nz,
                bytes=len(b)*(i+1),prefix=tag(''.join(s['sha256'] for s in report['shards']).encode()))
        if (i+1)%19==0 or n==1:
            print('completed',i+1,'blocks',file=sys.stderr,flush=True)
    return report


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),int(sys.argv[2])),sort_keys=True,indent=1))
