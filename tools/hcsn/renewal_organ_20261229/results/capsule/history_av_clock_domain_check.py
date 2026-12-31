"""Re-evaluate every retained word with the actual binary64 HIA and exact dyadic truncation."""
from pathlib import Path
import ctypes as ct,hashlib,os,json,math,subprocess,tempfile,sys,runpy
HERE=Path(__file__).resolve().parent
f=HERE/"history_av_clock_domain.py"
if hashlib.sha256(f.read_bytes()).hexdigest()!="3261c801a468bee632852d70e282d7383e3e5d85f6b093b12ace61b97c58ec3d":
    raise ValueError("sweep module")
s=runpy.run_path(str(f))
ref,ev,DEG,clock,need,sha,np=(s[k] for k in ("ref","ev","DEGREES","clock","need","sha","np"))
F=s["F"]

class Transport:
    def __init__(self,temp,lib):
        src=HERE/"history_av_clock_domain.c"
        self.source=sha(src.read_bytes())
        dest=temp/"terminal.so"
        need(not dest.exists())
        subprocess.run(["/usr/bin/cc","-std=c11","-O2","-fPIC","-shared",str(src),"-o",str(dest)],check=True)
        self.driver=ct.CDLL(str(dest.resolve()))
        self.fn=self.driver.terminal
        ptr=ct.c_void_p
        self.fn.argtypes=[ptr,ct.c_size_t,ct.c_size_t,ptr]+[ptr]*4
        self.fn.restype=ct.c_int
        self.sealed=ev["Native"](lib)
        self.m=self.sealed.m
        self.words=self.steps=0

    def evaluate(self,x):
        n,t=x.shape
        need(x.dtype==np.int8 and x.flags.c_contiguous)
        y=np.zeros(n,"<u8")
        m=self.m
        need(self.fn(x.ctypes.data,n,t,y.ctypes.data,m.lane_b,m.lane_a,m.delta,m.linear24)==0)
        actual=4*y.view("<f8")
        need(np.isfinite(actual).all())
        self.words+=n
        self.steps+=n*t
        return actual

def decode(codes,t):
    u=codes[:,None]//np.power(3,np.arange(t,dtype=np.uint64)[::-1])%3
    x=np.where(u==2,-1,u.astype(np.int8)).astype(np.int8)
    need(np.all(x[np.arange(len(x)),np.argmax(x!=0,axis=1)]==1))
    return np.ascontiguousarray(x)

def exact(x,k):
    n,t=x.shape
    y=np.zeros((((n+11)//12)*12,21),np.int64)
    y[:n,:t]=x
    a=y.reshape(-1,4,3,21).transpose(0,3,1,2)
    z=ref["truncated"](a,k,[k])[k]
    return z[:,t-1].reshape(-1)[:n]

def edge(limits,t,k):
    # Refilter within the retained words using the actual native score and a degree-specific radius.
    radius=4096*ref["tails"](limits,k)[t-1]
    cut=.5-((math.floor(radius*2**44)+1)/2**44)
    need(F(.5)-F(cut)>radius and cut>0.)
    return cut

def controls(obj):
    # Small exhaustive controls cover both signs, every tie pattern and short rollouts.
    out=[]
    for t in range(1,9):
        ar=np.arange(3**t,dtype=np.int64)[:,None]
        x=np.ascontiguousarray((ar//3**np.arange(t)[None,:]%3-1).astype("i1"))
        a=obj.evaluate(x)
        b=np.full((len(x),2,2),.5)
        r=b.copy()
        for u in x.T:
            q=clock.TABLE[u+1]
            b=q[:,:,0]*b+q[:,:,1]*r+q[:,:,2]
            r=q[:,:,3]*r+q[:,:,4]
        refval=-4*(r[:,0,0]-r[:,0,1])-1.5*(b[:,1,0]-b[:,1,1])-3*(r[:,1,0]-r[:,1,1])
        need(np.array_equal(a,refval) and np.array_equal(a,-a[::-1]))
        out.append(len(x))
    return out

def verify(tmp,info,lib):
    limits=ref["certificate"]()
    header,edges=s["header"](limits)
    need(info["header"]==sha(header.encode()) and len(info["layers"])==21)
    need(info["source"]==sha((HERE/"history_av_clock_domain.cpp").read_bytes()))
    raw=(tmp/"fringe.u64").read_bytes()
    need(sha(raw)==info["fringe"])
    codes=np.frombuffer(raw,dtype="<u8")
    need(len(codes)==len(np.unique(codes)))
    depth=np.searchsorted(3**np.arange(1,22,dtype=np.uint64),codes,side="right")
    need(np.all((1<=depth)&(depth<=21)))
    obj=Transport(tmp,lib)
    sanity=controls(obj)
    diff={k:0 for k in DEG}
    compared={k:0 for k in DEG}
    witnesses={}
    lengths=[]
    checked=0
    for t,row in enumerate(info["layers"],1):
        need(row["edge"]==edges[t] and row["canonical"]==(3**t-1)//2)
        keep=codes[depth==t]
        need(len(keep)==row["near"] and np.all(keep<2*3**t))
        checked+=len(keep)
        mismatch={k:0 for k in DEG}
        direct=hashlib.sha256()
        boundaries={k:edge(limits,t,k) for k in DEG}
        for a in range(0,len(keep),3072):
            x=decode(keep[a:a+3072],t)
            v=obj.evaluate(x)
            direct.update(v.astype("<f8").tobytes())
            truth=clock.quant(v)
            distance=abs(v*4096-np.rint(v*4096))
            for k in DEG:
                ii=np.flatnonzero(distance>=boundaries[k])
                if not len(ii):continue
                candidate=exact(x[ii],k)
                compared[k]+=len(ii)
                differs=truth[ii]!=candidate
                n=int(differs.sum())
                mismatch[k]+=n
                diff[k]+=n
                if n and k not in witnesses:
                    j=np.flatnonzero(differs)[0]
                    witnesses[k]=dict(t=t,x=x[ii[j]].tolist(),original=int(truth[ii[j]]),
                                      truncation=int(candidate[j]))
        if len(keep):print("depth",t,len(keep),mismatch,flush=True)
        lengths.append(dict(t=t,mismatch=mismatch,hia_sha256=direct.hexdigest()))
    need(checked==len(codes))
    return dict(sweep=info,checks=lengths,trigger_count=compared,different_up_to_sign=diff,
                first_mismatches=witnesses,short_controls=sanity,transport= obj.source,
                native_calls_including_controls=obj.words,native_symbol_steps=obj.steps,
                verification_source=sha(Path(__file__).read_bytes()),clock=ev["OBJECT"],
                ternary_words=sum(3**t for t in range(1,22)),orientation_representatives=sum((3**t-1)//2 for t in range(1,22)),
                scope="Exact agreement on the specified ternary finite-prefix Q12 readout. Other fields and raw logits excluded.")

if __name__=="__main__":
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        clock.emit(Path(sys.argv[2]),verify(d,s["sweep"](d,21),Path(sys.argv[1])))
