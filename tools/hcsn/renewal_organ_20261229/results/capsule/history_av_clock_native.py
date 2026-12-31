"""Cross-validate the integer HIA clock against Python exact integers and a six-state HIA binary64 baseline."""
from pathlib import Path
import ctypes as ct,runpy,json,itertools,sys,hashlib,statistics,subprocess,tempfile,time,os
os.environ.update(CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
import numpy as np

HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(x):
    if not x:raise ValueError("integer validation")
def pin(name,h):
    p=HERE/name
    need(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==h)
    return p

kernel=runpy.run_path(str(pin("history_av_clock_lower.py","772b8e7b4ba09421305e158a9fcf293ed3a51d482fcccae18ef1186a11009a0f")))
info=json.loads(pin("history_av_clock_lower.json","349ead848fe0a2e656f128d4ff062b014babc41864cc4173d3d64f00b614bbf3").read_bytes())
cross=json.loads(pin("history_av_clock_cross.json","f632761760ec2ccfded8a3f41311f385f39f568c834b5134df5e9a70e869bc7e").read_bytes())
file=pin("history_av_clock_integer.c","24a72e619644a94ec84d070c631c65f4a9bd4047a83a3717b61f72b40994cbb5")
ref=kernel["ref"]
P,C,W=kernel["P"],kernel["CAP"],kernel["W"]
clock=ref["clock"]
event=ref["event"]

def prepare(temp,lib,original):
    m=kernel["load_kernel"](lib,info)
    w=event["Native"](original).m
    dest=temp/"driver.so"
    (temp/file.name).open("xb").write(file.read_bytes())
    args=["/usr/bin/cc","-std=c11","-O3","-Wall","-Wextra","-Werror","-fno-fast-math",
          "-ffp-contract=off","-msse4.1","-fPIC","-shared",file.name,"-lm","-o",dest.name]
    subprocess.run(args,check=True,cwd=temp)
    driver=ct.CDLL(str(dest))
    tables=[(driver.integer,[m.fast,m.slow,m.boundary,m.q12]),(driver.binary,[w.lane_a,w.lane_b,w.delta,w.linear24])]
    for f,_ in tables:
        f.argtypes=[ct.c_uint]*2+[ct.c_void_p]*7
        f.restype=ct.c_int
    return m,tables,dict(args=args,driver=sha(file.read_bytes()),artifact=sha(dest.read_bytes()))

def call(table,x,trace=False):
    n,t=x.shape
    need(x.dtype==np.int8 and x.flags.c_contiguous and 1<=n<=65536 and 1<=t<=21)
    a=np.empty_like(x,dtype=np.uint16)
    b=np.empty((*x.shape,6),dtype=np.uint64) if trace else None
    f,args=table
    need(f(n,t,x.ctypes.data,a.ctypes.data,b.ctypes.data if trace else None,*args)==0)
    return a.astype(np.int32)-16384,b
def probes(m,tables):
    result={}
    n=0
    # Every half-integer score and the two adjacent numerators, both polarities.
    for q,h in itertools.product(range(16386),(-1,0,1)):
        x=(2*q+1)*(1<<(P-12))+h
        d=C//2 if x>=5*C else 0
        f=(3*(x-6*d))%8
        b=(x-6*d-3*f)//8
        need(0<=b<=C and 8*b+6*d+3*f==x)
        y=min(16384,q+int(h>0 or (h==0 and q%2)))
        need(m.q12(0,b,0,d,0,f)==16384+y and m.q12(b,0,d,0,f,0)==16384-y)
        n+=2
    for args in itertools.product((0,C//2,C),repeat=6):
        need(m.q12(*args)==16384+ref["head"](args,P))
        n+=1
    result["readout"]=n
    def samples(c,extra):
        l=c&(-c)
        u=pow(c//l,-1,C//l)
        values={0,1,C//2,C-1,C}
        for h in (-l,0,l):
            target=C//2+h-extra
            if target%l:continue
            k=(target//l*u)%(C//l)
            for i in range(min(5,l)):
                values.add(k+i*(C//l))
        return sorted(values)
    mask=(1<<64)-1
    for kind in ("fast","slow","boundary"):
        n=carry=even=odd=0
        for s,w in enumerate(W):
            c,g,h={"fast":(w[0],0,w[1]),"slow":(w[5],0,w[6]),"boundary":(w[3],w[2],w[4])}[kind]
            for b in ((0,1,2,C//2,C-1,C) if g else (0,)):
                for a in samples(c,g*b):
                    y=getattr(m,kind)(s,b,a) if g else getattr(m,kind)(s,a)
                    z=c*a+g*b+C*h
                    need(y==ref["nearest"](z,P) and 0<=y<=C)
                    n+=1
                    carry+=int((c*a&mask)+(g*b&mask)>mask)
                    if z%C==C//2:
                        odd+=int(z//C%2==1)
                        even+=int(z//C%2==0)
        need(odd and even and (carry or kind!="boundary"))
        result[kind]=dict(count=n,low_carries=carry,even=even,odd=odd)
    invalid=0
    for f,args in tables:
        for v in (-128,-2,2,127):
            x=np.array([v],dtype=np.int8)
            y=np.array([0],dtype=np.uint16)
            need(f(1,1,x.ctypes.data,y.ctypes.data,None,*args)==-2)
            invalid+=1
    result["rejected_external_symbols"]=invalid
    return result

def compare(tables,x):
    a,states=call(tables[0],x,True)
    b,_=call(tables[1],x)
    need(np.array_equal(a,b))
    coef=ref["coefficients"](P)
    reference=np.array([list(ref["integer_run"](w,P,coef)) for w in x.tolist()],dtype=np.uint64)
    need(np.array_equal(reference,states) and np.max(states)<=C)
    s=states.astype(np.int64)
    expected=np.array([ref["head"](z,P) for z in s.reshape(-1,6).tolist()],np.int32).reshape(x.shape)
    need(np.array_equal(expected,a))
    return a

def validate(tables,work):
    groups={}
    for w in ref["words"](work):
        groups.setdefault(len(w),[]).extend([w,[-j for j in w]])
    fringe=words=0
    for n,items in groups.items():
        x=np.array(items,np.int8)
        y=compare(tables,x)
        need(np.array_equal(y[1::2],-y[::2]))
        fringe+=x.size
        words+=x.shape[0]
    zeros=compare(tables,np.zeros((1,21),np.int8))
    need(not zeros.any())
    all8=np.array(list(itertools.product((-1,0,1),repeat=8)),np.int8)
    y=compare(tables,all8)
    need(np.array_equal(y,-y[::-1]))
    digests={}
    batch=[]
    for k,z in clock.synthetic(event["HOLD"],512,True).items():
        x=np.ascontiguousarray(clock.symbols(z).transpose(0,2,3,1).reshape(-1,21),np.int8)
        y=compare(tables,x)
        digests[k]=sha(y.reshape(-1,4,3,21).transpose(0,3,1,2).astype("<i2").tobytes())
        need(cross["groups"][str(k)]["q12_sha256"]==digests[k])
        batch.append(x[:1536])
    total=fringe+zeros.size+y.size*len(batch)+all8.size
    return dict(fringe_steps=fringe,fringe_words=words,all_8_steps=all8.size,neutral=21,synthetic=digests,
                synthetic_steps=y.size*len(batch),total_words=words+1+x.shape[0]*len(batch)+all8.shape[0],
                total_steps=total,state_checks=6*total,all_equal=True),np.concatenate(batch)
def timing(tables,x):
    rows=[]
    buffers=[np.empty(x.shape,np.uint16) for _ in tables]
    calls=[(f,(*x.shape,x.ctypes.data,b.ctypes.data,None,*args)) for (f,args),b in zip(tables,buffers)]
    for i in range(14):
        row={}
        for j in ((0,1) if i%2==0 else (1,0)):
            f,args=calls[j]
            w=time.perf_counter_ns()
            c=time.process_time_ns()
            status=f(*args)
            c=time.process_time_ns()-c
            w=time.perf_counter_ns()-w
            need(status==0)
            row[("integer","binary")[j]]=[c,w]
        need(np.array_equal(*buffers))
        if i>=2:rows.append(row)
    summary={}
    for i,k in enumerate(("cpu","wall")):
        values={}
        for key in ("integer","binary"):
            z=[r[key][i]/x.size for r in rows]
            values[key]=[min(z),statistics.median(z),max(z)]
        values["ratio_binary_to_integer"]=values["binary"][1]/values["integer"][1]
        summary[k]=values
    return dict(warmup=2,iterations=12,shape=list(x.shape),ns_per_step=summary,raw_cpu_wall_ns=rows,
                alternate_order=True,timed="one C call per batch per model without state dump, includes Q12 and output")

def main(lib,original,work,dest):
    with tempfile.TemporaryDirectory() as name:
        tmp=Path(name)
        if work is None:
            need(ref["second"]["enumerate_words"](tmp)==ref["sweep"])
            work=tmp
        m,tables,driver=prepare(tmp,lib,original)
        edge=probes(m,tables)
        print("probes",edge,flush=True)
        checked,x=validate(tables,work)
        print("checked",checked,flush=True)
        measured=timing(tables,x)
        print(measured["ns_per_step"],flush=True)
        clock.emit(dest,dict(integer=info["artifact_sha256"],binary=event["OBJECT"],driver=driver,
            probes=edge,checked=checked,timing=measured,source=sha(Path(__file__).read_bytes())))

if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[4]) if len(sys.argv)==5 else None,Path(sys.argv[3]))
