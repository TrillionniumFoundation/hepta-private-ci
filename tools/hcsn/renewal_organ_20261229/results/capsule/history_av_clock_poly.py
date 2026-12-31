"""Conditional polynomial form and dyadic truncation checks on the fixed AV clock."""
from pathlib import Path
from fractions import Fraction as F
import argparse,hashlib,importlib.util,itertools,json,math,os
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

HERE=Path(__file__).resolve().parent
SOURCE="028d51aae704badfff943ad3409e749bc4e12e67a79254efa78a8ae1187f8982"
STEPS=21
Q=4096
HOLD=756610293241

def need(x):
    if not x:raise ValueError("coefficient certificate failed")

def sha(b):return hashlib.sha256(b).hexdigest()
f=HERE/"history_av_clock.py"
need(sha(f.read_bytes())==SOURCE)
s=importlib.util.spec_from_file_location(f.stem,f)
clock=importlib.util.module_from_spec(s)
s.loader.exec_module(clock)
TABLE=clock.TABLE
need(np.array_equal(TABLE[0],TABLE[2,:,:,::-1]))
need(np.array_equal(TABLE[1,:,:,0],TABLE[1,:,:,1]))

def exact(x):return F.from_float(float(x))
def coefficients(which,active):
    g=[[exact(x) for x in row] for row in TABLE[1+int(active),which]]
    (b,B),(i,I),(h,H),(a,A),(c,C)=g
    need(b==B and all(x>=0 for row in g for x in row))
    need(max(b+i+h,B+I+H,a+c,A+C)<1-F(1,2**12))
    return ((a+A)/2,a-A,(c+C)/2,c-C,b,(i+I)/2,i-I,h-H)

def evolve(kind):
    coeffs=[coefficients(kind,z) for z in (0,1)]
    poly=[]
    m=[F(1,2)]
    d=[F(0)]
    r=[F(0)]
    # Each entry bounds one homogeneous coefficient. Max applies before advancing time.
    for t in range(1,STEPS+1):
        mm=[];dd=[];rr=[]
        for j in range(t+1):
            m0,d0,r0=(row[j] if j<t else F(0) for row in (m,d,r))
            m1,d1=(row[j-1] if j else F(0) for row in (m,d))
            mm.append(max(p*m0+abs(q)*d1/4+v*(j==0) for p,q,v,*_ in coeffs))
            dd.append(max(p*d0+abs(q)*m1+abs(c)*(j==1) for p,q,_,c,*_ in coeffs))
            rr.append(max(b*r0+i*d0+abs(g)*m1+abs(h)*(j==1) for _,_,_,_,b,i,g,h in coeffs))
        m,d,r=mm,dd,rr
        need(not any(m[1::2]) and not any(d[0::2]) and not any(r[0::2]))
        poly.append((m,d,r))
    return poly

def envelope():
    fast=evolve(0)
    slow=evolve(1)
    z=[]
    for (_,d,_),(_,t,s) in zip(fast,slow):
        z.append([4*a+F(3,2)*b+3*c for a,b,c in zip(d,s,t)])
    return z

def certificate():
    # Floating operations on an invariant nonnegative [0,1] state cube.
    unit=F(1,2**52)
    ea=eb=F(0)
    result=[]
    for row in envelope():
        aa=max(exact(z) for z in TABLE[:,:,3,:].flat)
        bb=max(exact(z) for z in TABLE[:,:,0,:].flat)
        gg=max(exact(z) for z in TABLE[:,:,1,:].flat)
        ea,eb=aa*ea+2*unit,bb*eb+gg*ea+4*unit
        rounding=7*(2*ea+unit)+F(3,2)*(2*eb+unit)+32*unit
        result.append((row,rounding))
    return result

def tails(limits,k):
    return [sum(row[k+1:],F(0))+error for row,error in limits]

def quantized(limits,k):
    # When the exact arguments are within e, the two nearest-integer roundings differ by <= 1+e.
    return [math.floor(x*Q)+1 for x in tails(limits,k)]

def bound_record(limits):
    out={}
    for k in range(1,22,2):
        eps=max(tails(limits,k))
        out[k]=dict(max_bound_exact=str(eps),decimal_display=float(eps),
                    quantized_errors=quantized(limits,k))
    return out

DYS=1<<76
DT=76

def integer_coeffs():
    rows=[]
    for i in (0,1):
        q=[]
        for j in (0,1):
            v=coefficients(i,j)
            need(all((x*DYS).denominator==1 for x in v))
            z=[int(x*DYS) for x in v]
            need(z[1]%4==0)
            q.append(z)
        rows.append(q)
    return np.array(rows,dtype=object)

def round_clip(n,shift):
    # n / 2**shift already includes the factor Q=4096.
    a=abs(n)
    z=a>>shift
    r=a-(z<<shift)
    half=1<<(shift-1)
    z+=int(r>half or (r==half and z&1))
    return (-1 if n<0 else 1)*min(4*Q,z)

def truncated(symbols,kmax,out):
    # All polynomial coefficients are exact integers over 2*(2**76)**step.
    need(kmax%2==1 and all(k<=kmax and k%2 for k in out))
    x=symbols.transpose(0,2,3,1).reshape(-1,STEPS)
    need(np.isin(x,(-1,0,1)).all())
    n=len(x)
    m=np.zeros((2,(kmax+1)//2,n),dtype=object)
    d=m.copy()
    r=m.copy()
    m[:,0]=1
    coeff=integer_coeffs()
    results={k:[] for k in out}
    scale=2
    for j,u in enumerate(x.T):
        active=(u!=0).astype(np.int64)
        p,q,v,c,b,i,g,h=coeff[:,active,:].transpose(2,0,1)
        sx=u.astype(object)
        q=q*sx
        g=g*sx
        c=c*sx
        h=h*sx
        mnew=p[:,None,:]*m
        mnew[:,0]+=v*scale
        mnew[:,1:]+=(q//4)[:,None,:]*d[:,:-1]
        dnew=p[:,None,:]*d+q[:,None,:]*m
        dnew[:,0]+=c*scale
        rnew=b[:,None,:]*r+i[:,None,:]*d+g[:,None,:]*m
        rnew[:,0]+=h*scale
        m,d,r=mnew,dnew,rnew
        scale*=DYS
        w=np.cumsum(-8*d[0]-3*r[1]-6*d[1],axis=0)
        shift=(j+1)*DT+2-12
        for k in out:
            y=np.fromiter((round_clip(v,shift) for v in w[(k-1)//2]),dtype=np.int64,count=n)
            results[k].append(y)
    return {k:np.stack(v,axis=-1).reshape(-1,4,3,21).transpose(0,3,1,2) for k,v in results.items()}

def project(y):
    d=y.sum(axis=-1)
    v=d[:,:,0]-d[:,:,1]
    a=d[:,:,2]-d[:,:,3]
    return clock.shifted(v,1),4*a

def verify_bound(v,a,active):
    # Both factors include three comparisons per repetition, with the visual branch shifted by one.
    ev=6*np.array([0]+active[:-1],dtype=np.int64)
    ea=24*np.array(active,dtype=np.int64)
    delta=np.abs(v)*ea+np.abs(a)*ev+ev*ea
    return delta.sum(axis=-1)

def direct(symbols):
    q=clock.track(symbols,"hcsn")
    return q[...,3]

def classify(symbols,limits,levels):
    truth=direct(symbols)
    u,b=project(truth)
    actual=(u*b).sum(-1)
    out={}
    for k,y in truncated(symbols,max(levels),levels).items():
        diff=np.abs(truth-y)
        active=quantized(limits,k)
        need(np.all(diff<=np.array(active)[None,:,None,None]))
        v,a=project(y)
        score=(v*a).sum(-1)
        bound=verify_bound(v,a,active)
        need(np.all(np.abs(score-actual)<=bound))
        certified=np.abs(score)>bound
        equal=np.sign(score)==np.sign(actual)
        need(np.all(equal[certified]))
        out[k]=dict(scalar_outputs=diff.size,scalar_disagreements=int((diff!=0).sum()),
                    max_abs_integer=int(diff.max()),pairs=len(u),
                    different_decisions=int((~equal).sum()),certified_stable=int(certified.sum()))
    return out

def run(n,batch):
    need(sha(TABLE.tobytes())=="975b0f165a71f5026aa038f0a5c78a8d9c29b3ddc68cd68c3980f9c9786413e5")
    limits=certificate()
    bounds=bound_record(limits)
    levels=[1,3,5,7]
    x=clock.synthetic(HOLD,512,True)
    need(1<=n<=512)
    agg={}
    for tag,series in x.items():
        total={}
        for i in range(0,n,batch):
            data=series[i:min(i+batch,n)]
            r=classify(clock.symbols(data),limits,levels)
            for k,q in r.items():
                prev=total.setdefault(k,{})
                for key,z in q.items():
                    prev[key]=max(prev.get(key,0),z) if key=="max_abs_integer" else prev.get(key,0)+z
        agg[tag]=total
        print("synthetic",tag,n,total[3],flush=True)
    rng=np.random.default_rng(904727271)
    controls=rng.integers(-1,2,size=(8,21,4,3),dtype=np.int64)
    controls[0]=0
    controls[1]=1
    controls[2]=-1
    controls[3,:,::2,:]=1
    controls[3,:,1::2,:]=-1
    extreme=classify(controls,limits,[1,3,5,7,21])
    return dict(model=SOURCE,program=sha(Path(__file__).read_bytes()),table=sha(TABLE.tobytes()),
                max_floating_bound=float(max(q for row,q in limits)),bounds=bounds,control=extreme,
                synthetic_seed=HOLD,synthetic=agg,source_assets_accessed=False,
                scope="Fixed 21-symbol ternary HCSN linear AV-clock head. Condition on activity masks. No media.")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--n",type=int,default=512)
    p.add_argument("--batch",type=int,default=32)
    a=p.parse_args()
    clock.emit(a.output,run(a.n,a.batch))
