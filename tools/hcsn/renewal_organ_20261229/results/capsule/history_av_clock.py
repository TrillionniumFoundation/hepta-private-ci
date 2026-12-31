"""Direct event-clock fields. No use of source corpora or labels in this module."""
import argparse,hashlib,itertools,json,math,os
from fractions import Fraction
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

HERE=Path(__file__).resolve().parent
# Upstream affine table with axes [input+1, fast/slow, coefficient, paired lane].
TABLE=np.array([[[[0.6872892789255282,0.6872892789255282],[0.007664641789687998,0.021147437053178796],[0.05729363846409977,0.11746838502421625],[0.7352885530397771,0.6586088466097263],[0.21521797023672268,0.2043644199604641]],[[0.9631944169938543,0.9631944169938543],[0.0010418169375106378,0.003020855781544576],[0.006629795178059193,0.013507484912337487],[0.9697187214731215,0.9590974926450304],[0.024619544698824165,0.024485160518998725]]],[[[0.6872892789255282,0.6872892789255282],[0.013002732391554804,0.013002732391554804],[0.07637282950471556,0.07637282950471556],[0.7049517699598625,0.7049517699598625],[0.21097424303894213,0.21097424303894213]],[[0.9631944169938543,0.9631944169938543],[0.0018015178114007704,0.0018015178114007704],[0.00879510623249541,0.00879510623249541],[0.9656415405086569,0.9656415405086569],[0.02456801717530777,0.02456801717530777]]],[[[0.6872892789255282,0.6872892789255282],[0.021147437053178796,0.007664641789687998],[0.11746838502421625,0.05729363846409977],[0.6586088466097263,0.7352885530397771],[0.2043644199604641,0.21521797023672268]],[[0.9631944169938543,0.9631944169938543],[0.003020855781544576,0.0010418169375106378],[0.013507484912337487,0.006629795178059193],[0.9590974926450304,0.9697187214731215],[0.024485160518998725,0.024619544698824165]]]],dtype="<f8")
DECAY=TABLE[1,:,[0,3],0].T.reshape(4)
GAIN=4.695179462432861
COLS=("prior","ready","slow","coupled","cubic")
ROWS=((1,0,0,0,0),(0,1,0,0,0),(0,0,0,1,0),(0,0,0,0,1),(1,0,-1,0,0),
      (2,-1,0,0,0),(2,0,-1,0,0),(2,0,0,0,1),(0,0,0,2,1),(0,2,-1,0,0))
SEED=390149007
Q=4096

def need(x):
    if not x:raise ValueError("clock consistency")

def sha(b):return hashlib.sha256(b).hexdigest()

def emit(path,z):
    b=(json.dumps(z,indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    path.open("xb").write(b)
    print(path.name,len(b),sha(b),flush=True)

def symbols(x):
    # Time by modality. Each of the three delays has its own independent state.
    need(x.shape[-2:]==(24,4) and x.dtype==np.int64 and np.all((x>=0)&(x<=2**38)))
    return np.stack([np.sign(x[...,3:,:]-x[...,3-j:24-j,:]) for j in (1,2,3)],axis=-1)

def attr(u):
    f,r,s,t=np.moveaxis(u,-1,0)
    v=f-(5/16)*s-(3/4)*t+8192*f*f*f+16384*f*f*r+8192*f*r*r
    return np.stack([f*GAIN,-4*r,4*s,-4*r-1.5*s-3*t,v],-1)

def quant(z):
    need(np.isfinite(z).all())
    return np.rint(np.clip(z,-4,4)*Q).astype(np.int64)

def track(inputs,kind):
    need(inputs.ndim==4 and inputs.shape[1:]==(21,4,3) and np.isin(inputs,(-1,0,1)).all())
    signals=inputs.transpose(0,2,3,1).reshape(-1,21)
    b=np.full((len(signals),2,2),.5)
    a=b.copy()
    e=np.zeros((len(signals),4))
    out=[]
    for z in signals.T:
        if kind=="ewma":
            e=DECAY*e+(1-DECAY)*z[:,None]
            u=e*np.array([1/GAIN,-.25,.25,-.25])
        else:
            need(kind in ("hcsn","reset"))
            if kind=="reset":a.fill(.5);b.fill(.5)
            coeff=TABLE[z+1]
            b=coeff[:,:,0]*b+coeff[:,:,1]*a+coeff[:,:,2]
            a=coeff[:,:,3]*a+coeff[:,:,4]
            u=np.stack([b[:,:,0]-b[:,:,1],a[:,:,0]-a[:,:,1]],-1).reshape(-1,4)
        out.append(quant(attr(u)))
    return np.stack(out,axis=1).reshape(len(inputs),4,3,21,5).transpose(0,3,1,2,4)

def pool(fields):
    h=fields.sum(axis=-2)
    return (h[...,::2,:]-h[...,1::2,:]).copy()

def shifted(x,k):
    if k==0:return x
    u=np.zeros_like(x)
    u[:,k:]=x[:,:-k]
    return u

def apply(v,params):
    # One-step pre-emphasis on the audio branch; a later offset delays the visual branch.
    w,lag,edge,innovation=params
    q=(v@np.asarray(w,dtype=np.int64))
    if edge:q=2*q-shifted(q,3)*edge
    a,b=q[:,:,0],q[:,:,1]
    a=shifted(a,lag)
    b=4*b-innovation*shifted(b,1)
    return a,b

def score(a,b):
    cross=(a*b).sum(-1)
    va=(a*a).sum(-1)
    vb=(b*b).sum(-1)
    return cross,va,vb

def advantage(d,u,v):
    # Bounded and exact signed squared cosine. No denominator for a silent difference.
    d,u,v=int(d),int(u),int(v)
    need(u>=0 and v>=0 and d*d<=u*v)
    return Fraction(d*abs(d),u*v) if u*v else Fraction(0)

def synthetic(seed,per,hold=False):
    # A shared timing template per pair. Correlated modalities, independent timing jitter per take.
    rng=np.random.default_rng(seed)
    t=np.arange(24,dtype=float)[None,None,:,None]
    u=(t+.5)/24
    warp=24*(u+.5*u*(1-u))
    raw=t+.5
    result={}
    for lead in ((-.6,.4,1.6,2.8) if hold else (0.,.75,1.5,2.25)):
        shape=(per,2,1,7)
        loc=rng.uniform(-2,26,size=(per,1,1,7))+rng.normal(size=shape)*(.70 if hold else 1.1)
        width=rng.uniform(1.0,3.5 if hold else 2.5,size=shape)
        amp=rng.uniform(.3,1.3,size=shape)
        grid=warp if hold else np.where(rng.random((per,1,1,1))>.5,raw,warp)
        rows=[]
        for modality in range(2):
            lag=modality*lead+.30*rng.normal(size=shape)
            z=(grid-loc-lag)/(width*(1. if modality else 1.15))
            envelopes=(np.exp(-.5*z*z)*amp*rng.uniform(.65,1.35,size=shape)).sum(-1)
            z=envelopes+rng.normal(size=(per,2,24))*(.16 if hold else .10)
            step=8 if hold else 128
            rows.append(np.rint(np.maximum(0,z+1)*step).astype(np.int64))
        x=np.concatenate(rows,axis=1).transpose(0,2,1)
        result[str(lead)]=x
    return result

def evaluate(cross,va,vb):
    coef=(cross.astype(float)*np.abs(cross))/np.maximum(va.astype(float)*vb,1.)
    need(np.max(np.abs(coef))<=1+1.e-12)
    return dict(accuracy=float((cross>0).mean()+.5*(cross==0).mean()),mean=float(coef.mean()),
                ties=int((cross==0).sum()),n=len(cross))

def select(rows):
    # Equal architecture family and equal search size for the two state equations.
    arms={}
    x=np.concatenate(list(rows.values()))
    h=symbols(x)
    for kind in ("hcsn","ewma"):
        v=pool(track(h,kind))
        ranked=[]
        for p in itertools.product(ROWS,(0,1,2),(0,1,2),(0,2,3)):
            z=score(*apply(v,p))
            groups=np.stack([np.split(m,len(rows)) for m in z],axis=1)
            stats=[evaluate(*g) for g in groups]
            gain=np.array([m["mean"] for m in stats])
            metric=float(gain.mean()+gain.min()/4.)
            ranked.append(dict(metric=metric,params=p,groups=stats))
        ranked.sort(key=lambda x:-x["metric"])
        arms[kind]=dict(best=ranked[0],count=len(ranked),runner_up=ranked[1]["metric"])
    return arms

def seal():
    train=synthetic(SEED,384)
    z=select(train)
    return dict(seed=SEED,groups=list(train.keys()),selection=z,symbols=sha(symbols(np.concatenate(list(train.values()))).astype("i1").tobytes()),
                columns=COLS,decays=DECAY.tolist(),labels="synthetic aligned only",
                source=sha(Path(__file__).read_bytes()))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    args=p.parse_args()
    emit(args.output,seal())
