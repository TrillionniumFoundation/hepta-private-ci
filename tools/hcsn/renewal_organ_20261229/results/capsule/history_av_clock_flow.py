"""Direct integer HIA crossing clocks and paired audiovisual score. No participant metadata in infer()."""
from pathlib import Path
from fractions import Fraction as F
import argparse,hashlib,runpy,sys,os,tempfile,json,math
os.environ.update(CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
import numpy as np

HERE=Path(__file__).resolve().parent
def need(q):
    if not q:raise ValueError("crossing clock contract")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(name,h):
    p=HERE/name
    need(not p.is_symlink() and p.is_file() and sha(p.read_bytes())==h)
    return p

SOURCE="a7848b98db21f5311a79dff33e47f5ac07479559830eb8b45b5225431d502ad0"
NATIVE="ba39517d9fcd882d8f06484dcb7b90fee353d5522f8f839abb748ca60c70a6e3"
src=runpy.run_path(str(pin("history_av_clock_flow_source.py",SOURCE)))
native=runpy.run_path(str(pin("history_av_clock_native.py",NATIVE)))
clock=native["clock"]
event=native["event"]
ARMS=("main","previous","recent","broad","level","reset","ewma","linear","lag0","reverse","phase")
CONTRASTS=("chance",)+ARMS[1:]
PACK=np.asarray([*range(1,13),1,2,1],np.int8).tobytes()
PREVIOUS=pin("history_av_clock.i8","d871b21b7a3e5e3ca95028b7df8261d6527511ee5a753ba8495f689798f44ef0")
def weights(emit):
    p=HERE/"history_av_clock_flow.i8"
    if emit:p.open("xb").write(PACK)
    raw=pin(p.name,sha(PACK)).read_bytes()
    w=np.frombuffer(raw,np.int8).astype(np.int64)
    return w[:12],w[12:]

def profile(x):
    # Nearest rank 10th and 90th percentiles. Round the nonnegative scaled difference half up.
    n=x.shape[0]
    need(n in (24,44) and x.shape==(n,4) and x.dtype==np.int64 and np.all((0<=x)&(x<=1<<38)))
    y=np.sort(x,axis=0)
    lo,hi=y[(n-1)//10],y[(9*n-1)//10]
    width=hi-lo
    z=np.clip(x-lo,0,width)
    q=(24*z+width)//(2*np.maximum(1,width))
    need(np.all((0<=q)&(q<=12)))
    return q

def crossing(q,thresholds):
    level=(q[...,None]>=thresholds).astype(np.int8)
    z=np.stack([level[2:]-level[2-j:len(q)-j] for j in (1,2)],-1)
    for j in (1,2):
        need(np.array_equal(z[...,j-1].sum(-1),q[2:]-q[2-j:len(q)-j]))
    return z

def words(z):
    # Window i holds symbols i..i+20. Evaluate the first window at every step and append final readouts.
    w=np.lib.stride_tricks.sliding_window_view(z,21,axis=0)
    return np.ascontiguousarray(w.reshape(-1,21),np.int8)

def pools(y):
    a=y.reshape(-1,4,12,2,21).sum((2,3),dtype=np.int64)
    return np.concatenate((a[0].T,a[1:,:,-1]),axis=0)

def linear(w):
    # Sign-linear control conditional on the entire active mask. Suppress only feedback into the mean.
    m=np.full((len(w),2),.5)
    d=np.zeros_like(m)
    z=np.zeros_like(m)
    out=[]
    for u in w.T:
        b,g,h,a,c=clock.TABLE[u+1].transpose(2,0,1,3)
        z=b[...,0]*z+.5*(g[...,0]+g[...,1])*d+(g[...,0]-g[...,1])*m+(h[...,0]-h[...,1])
        d=.5*(a[...,0]+a[...,1])*d+(a[...,0]-a[...,1])*m+(c[...,0]-c[...,1])
        m=.5*((a[...,0]+a[...,1])*m+c[...,0]+c[...,1])
        out.append(clock.quant(-4*d[:,0]-1.5*z[:,1]-3*d[:,1]))
    return np.stack(out,axis=1)

def ewma(w):
    z=w.reshape(-1,4,3,21).transpose(0,3,1,2)
    f=clock.track(z,"ewma")[...,3]
    return f.transpose(0,2,3,1).reshape(-1,21)

def contrast(x,filt):
    v=x[:,0]-x[:,1]
    a=x[:,2]-x[:,3]
    return sum(k*v[j:j+len(v)-2] for j,k in enumerate(filt)),a[2:]

class Clock:
    def __init__(self,tables,w):
        self.tables=tables
        self.count=self.steps=0
        self.thresholds,self.filt=w
        self.params=event["weights"](PREVIOUS)[0]
        self.reset=self.checked(np.arange(-1,2,dtype=np.int8).reshape(3,1)).reshape(-1)

    def checked(self,w):
        y=native["call"](self.tables[0],w)[0]
        need(np.array_equal(y,native["call"](self.tables[1],w)[0]))
        self.steps+=w.size
        self.count+=1
        return y.astype(np.int64)

    def previous(self,old):
        s=clock.symbols(old[None])
        y=self.checked(np.ascontiguousarray(s.transpose(0,2,3,1).reshape(-1,21),np.int8))
        f=y.reshape(1,4,3,21).transpose(0,3,1,2)
        need(np.array_equal(f,clock.track(s,"hcsn")[...,3]))
        p=np.zeros(f.shape+(5,),np.int64)
        p[...,3]=f
        a,b=clock.apply(clock.pool(p),self.params)
        return a[0],b[0]

    def streams(self,old,x,broad):
        q=profile(x)
        w=words(crossing(q,self.thresholds))
        current=pools(self.checked(w))
        v,a=contrast(current,self.filt)
        out=dict(main=(v,a),previous=self.previous(old),level=contrast(q[2:],self.filt),
                 reset=contrast(pools(self.reset[w+1]),self.filt),
                 ewma=contrast(pools(ewma(w)),self.filt),linear=contrast(pools(linear(w)),self.filt),
                 lag0=contrast(current,(0,0,1)),reverse=(v,a[::-1]),phase=(v,np.roll(a,len(a)//2)))
        for key,z in (("recent",x[12:36]),("broad",broad)):
            r=words(crossing(profile(z),self.thresholds))
            out[key]=contrast(pools(self.checked(r)),self.filt)
        need(set(out)==set(ARMS))
        return out

    def receipt(self):
        return dict(steps_each=self.steps,batches=self.count,matched_quantized=True,
                    integer=native["info"]["artifact_sha256"],binary=event["OBJECT"],native=NATIVE)

def score(x,y,h=None):
    need(x.shape==y.shape and x.dtype==y.dtype==np.int64)
    need(max(abs(x).max(),abs(y).max())<2**23)
    d=int(x@y)
    a,b=int(x@x),int(y@y)
    r=F(1,2)*(int(d>0)+int(d>=0)),clock.advantage(d,a,b)
    if h is not None:need(event["signed"](h,x,y)==r)
    return r

def infer(c,h,old,x,broad):
    out=c.streams(old,x,broad)
    return {k:score(*out[k],h) for k in ARMS}

def comparison(rows,key):
    a=[v["main"] for v in rows]
    b=[(F(1,2),F(0)) if key=="chance" else v[key] for v in rows]
    diff=[tuple(x-y for x,y in zip(i,j)) for i,j in zip(a,b)]
    matrix=[[0 for _ in range(3)] for _ in range(3)]
    for u,v in zip(a,b):matrix[int(2*u[0])][int(2*v[0])]+=1
    report={}
    for i,label in enumerate(("accuracy","margin")):
        subject=[(u[i]+v[i])/2 for u,v in zip(diff[::2],diff[1::2])]
        report[label]=dict(up=sum(x>0 for x in subject),down=sum(x<0 for x in subject),
                     flat=sum(x==0 for x in subject),mean=float(sum(subject)/len(subject)))
    return dict(matrix=matrix,people=report)

def summarize(rows):
    need(len(rows)==10 and all(set(r)==set(ARMS) for r in rows))
    rates={k:dict(accuracy=float(sum(r[k][0] for r in rows)/10),
                  margin=float(sum(r[k][1] for r in rows)/10)) for k in ARMS}
    return dict(people=5,pairs=10,rates=rates,tests={k:comparison(rows,k) for k in CONTRASTS})
def pack(pair):
    return tuple(np.stack([pair[r][k][j] for j in (0,1) for r in (0,1)],1) for k in range(3))

def public(args,tables,driver,w):
    ids=args.blocks
    need(args.output.is_dir() and sorted(set(ids))==ids and set(ids)<=set(range(4)))
    dest={i:args.output/("history_av_clock_flow_%d.json"%i) for i in ids}
    need(not any(p.exists() or p.is_symlink() for p in dest.values()))
    reader=src["Data"]()
    for i in ids:
        h=event["previous"].Hia(args.deps)
        c=Clock(tables,w)
        reader.seal=hashlib.sha256()
        start=reader.received
        rows=[infer(c,h,*pack(pair)) for j in range(5+5*i,10+5*i) for pair in reader.collect(j)]
        clock.emit(dest[i],dict(block=i,summary=summarize(rows),segments=20,source=reader.receipt(),
            member_request_bytes=reader.received-start,hia=h.receipt(),clock=c.receipt(),driver=driver,
            source_sha256=SOURCE,model=sha(Path(__file__).read_bytes()),weights=sha(PACK)))

def synthetic(rng,lag):
    t=np.arange(44)
    base=np.linspace(7,37,7)+rng.uniform(-1.5,1.5,7)
    gains=rng.uniform(.45,1.25,7)
    items=[]
    for _ in range(2):
        centers=base+rng.normal(size=7)*.7+rng.normal()*.6
        scales=rng.uniform(1.1,2.4,7)
        power=gains*rng.uniform(.6,1.4,7)
        raw=[]
        for modality in (0,1):
            loc=centers+lag*modality+rng.normal(size=7)*.35
            u=(t[:,None]-loc)/(scales*(1 if modality else 1.15))
            z=np.exp(-.5*u*u)@(power*rng.uniform(.6,1.4,7))
            z=z+rng.normal(size=44)*.12+.1+.12*np.cos(t/13+rng.uniform(0,6))
            raw.append(z.clip(0)*rng.uniform(.25,1.75)+rng.uniform(.05,.3))
        main=np.stack(raw)
        alt=(main+.08*rng.normal(size=(2,44))).clip(0)
        old=alt.copy()
        old[1]=old[1]**4
        u=(np.arange(24)+.5)/24
        samples=11.5+24*(u+.5*u*(1-u))
        old=np.stack([np.interp(samples,t,q) for q in old])
        items.append([np.rint(65536*z).astype(np.int64) for z in (old,main,alt)])
    return pack(items)

def fixture():
    import io,csv,wave
    samples=np.arange(3*48000)
    def tone(freq):
        buf=io.BytesIO()
        z=np.rint(4000*np.sin((2*math.pi*freq/48000)*samples)).astype("<i2")
        with wave.open(buf,"wb") as w:
            w.setparams((1,2,48000,len(z),"NONE","none"))
            w.writeframes(z.tobytes())
        return src["voice"](buf.getvalue())
    mid,a=tone(1000)
    high,b=tone(5000)
    need(np.all(mid>100*high) and np.all(np.abs(a-b)<=200))
    raw=io.StringIO()
    writer=csv.writer(raw)
    marks=(36,45,48,54,61,67,62,66,63,65)
    writer.writerow(["timestamp","confidence"]+[k for j in marks for k in ("x_%d"%j,"y_%d"%j)])
    for i in range(90):
        writer.writerow([i/30,1,0,0,100,0,0,0,50,0,0,0,0,10,0,0,0,20,0,0,0,10])
    a,b=src["mouth"](raw.getvalue().encode())
    need(np.all(a==round(.15*(1<<20))) and np.all(b==round(.4*(1<<20))))
    return True

def control(args,tables,driver,w):
    fixture()
    h=event["previous"].Hia(args.deps)
    c=Clock(tables,w)
    z=np.full((44,4),2**38,np.int64)
    empty=infer(c,h,z[:24],z,z)
    need(all(v==(F(1,2),0) for v in empty.values()) and not profile(z).any())
    need(summarize([empty]*10)["tests"]["chance"]["people"]["accuracy"]["flat"]==5)
    seed=297670991
    rng=np.random.default_rng(seed)
    checks=0
    for _ in range(4):
        data=synthetic(rng,.5)
        a=infer(c,h,*data)
        b=infer(c,None,*[x*np.arange(1,5)+np.arange(4) for x in data])
        need(a==b)
        for order in ([1,0,2,3],[0,1,3,2],[1,0,3,2]):
            b=infer(c,None,*[x[:,order] for x in data])
            for k in ARMS:
                if order==[1,0,3,2]:need(a[k]==b[k])
                else:need(a[k][0]+b[k][0]==1 and a[k][1]==-b[k][1])
            checks+=1
    groups={}
    for lag in (-1.,0.,1.,2.):
        rows=[infer(c,None,*synthetic(rng,lag)) for _ in range(64)]
        groups[lag]={k:dict(correct=float(sum(r[k][0] for r in rows)),n=len(rows),
                              differences=sum(r[k][0]!=r["main"][0] for r in rows),
                              margin=float(sum(r[k][1] for r in rows)/len(rows))) for k in ARMS}
    requirements={}
    for n in range(1,21):
        k=next(i for i in range(n+2) if 20*sum(math.comb(n,j) for j in range(i,n+1))<=2**n)
        prob=sum(math.comb(n,j)*3**j for j in range(k,n+1))/4**n
        requirements[n]=dict(min_wins=k if k<=n else None,power_at_point75=prob)
    clock.emit(args.output,dict(synthetic_only=True,seed=seed,swap_tests=checks,affine_cases=4,constant=True,
                fixture=True,groups=groups,clock=c.receipt(),hia=h.receipt(),driver=driver,
                source_sha256=SOURCE,model=sha(Path(__file__).read_bytes()),weights=sha(PACK),sign_test=requirements))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("control","public"))
    for name in ("deps","lib","original","output"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--emit",action="store_true")
    p.add_argument("--blocks",nargs="+",type=int,default=[0,1,2,3])
    args=p.parse_args()
    need(not args.emit or args.mode=="control")
    w=weights(args.emit)
    with tempfile.TemporaryDirectory() as t:
        _,tables,driver=native["prepare"](Path(t),args.lib,args.original)
        (control if args.mode=="control" else public)(args,tables,driver,w)
