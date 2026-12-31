"""Cross-utterance HIA timing edits. Inputs are anonymous envelopes. No network access."""
import os,sys,ctypes as ct,hashlib,json,runpy,tempfile,math,struct
from fractions import Fraction as F
from pathlib import Path
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np
P=Path(__file__).resolve().parent
def need(q):
    if not q:raise ValueError("timing field")
def sha(z):return hashlib.sha256(z).hexdigest()
def module(name,h):
    p=P/name
    need(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==h)
    return runpy.run_path(str(p))
FLOW="85f5c892f926425e2aa64de8accecb77c69d02037f679b54a881834c171c08af"
NATIVE="351d76dda4ab39ffce43440a281c5cbae4f76231f4753a86ce0b4c6a3b8fa992"
flow=module("history_av_clock_flow.py",FLOW)
native=module("history_av_cross_native.py",NATIVE)
clock=native["clock"]
ref=native["ref"]
AXIS=(-4,-2,0,2,4)
SEED=(0,0,1,0,0)
HEADS=("clock","reset","ewma","level","linear")
MAX=2**20
PUSH=16
GAIN=239
def packet(w):
    need(len(w)==5 and all(type(v)is int and 0<=v<=65535 for v in w) and sum(w)>0)
    return struct.pack("<5H",*w)
def normalize(w):
    b=math.gcd(*w)
    need(b>0)
    z=tuple(k//b for k in w)
    packet(z)
    return z

class Sensors:
    def __init__(self,a,b,work):
        self.libs,self.driver,self.ops,self.config=native["prepare"](a,b,work)
        self.steps=self.rows=0
        self.unit=ref["fixed"]([1],49,ref["coefficients"](49))
        need(self.unit>0)
        self.w=flow["weights"](False)
    def run(self,bits,lag):
        n,t=bits.shape
        need(bits.flags.c_contiguous and bits.dtype==np.uint8 and 1<=n<=65536 and t==21+lag)
        out=[np.empty((n,21),np.uint16) for _ in range(2)]
        for j,p in enumerate((32,49)):
            v=ct.byref(self.ops,j*4*ct.sizeof(ct.c_void_p))
            need(self.driver.run(v,p,lag,n,21,bits.ctypes.data,out[j].ctypes.data)==0)
        need(np.array_equal(*out))
        self.steps+=out[0].size
        return out[0].astype(np.int64)-16384
    def emit(self,x):
        need(x.shape==(44,4) and x.dtype==np.int64)
        q=flow["profile"](x)
        k,_=self.w
        z=flow["crossing"](q,k)
        w=flow["words"](z)
        y=[]
        masks=q[...,None]>=k
        for lag in (1,2):
            u=np.lib.stride_tricks.sliding_window_view(masks[2-lag:],21+lag,axis=0)
            bits=np.ascontiguousarray(u.reshape(-1,21+lag),dtype=np.uint8)
            y.append(self.run(bits,lag).reshape(22,4,12,21))
        pool=flow["pools"]
        main=pool(np.stack(y,-2))
        pulse=self.unit*(2*q[2:]-q[1:-1]-q[:-2])
        need(np.array_equal(pulse,pool(self.unit*w.astype(np.int64))))
        vals=(main,pulse,pool(flow["ewma"](w)),q[2:],pool(flow["linear"](w)))
        need(all(v.shape==(42,4) and v.dtype==np.int64 and abs(v).max()<=393216 for v in vals))
        self.rows+=1
        return dict(zip(HEADS,vals))
    def info(self):return dict(driver=self.config,clock32=native["receipt"]["artifact_sha256"],
        clock49=native["old"]["artifact_sha256"],checks_each=self.steps,rows=self.rows,unit=self.unit)

# The shifter is part of the test harness. An edit receives neither the delay nor uncut streams.
def observe(x,delta):
    need(type(delta)is int and -4<=delta<=4 and tuple(x)==HEADS)
    return {k:np.column_stack((z[4:38,:2],z[4-delta:38-delta,2:]))for k,z in x.items()}

def views(obs,support):
    p=1 if support else -1
    out={}
    for k,z in obs.items():
        need(z.shape==(34,4)and z.dtype==np.int64 and abs(z).max()<=393216)
        u=z[:,0]+p*z[:,1]
        v=z[:,2]+p*z[:,3]
        out[k]=(u[2:28]+2*u[3:29]+u[4:30],np.stack([v[4+j:30+j]for j in AXIS]))
    return out
def centered(x,y):
    a,b=map(lambda z:list(map(int,z)),(x,y))
    need(len(a)==len(b)==26)
    return 26*sum(u*v for u,v in zip(a,b))-sum(a)*sum(b)
def signed(a,b):
    d=centered(a,b)
    n=centered(a,a)*centered(b,b)
    need(d*d<=n)
    return F(d*abs(d),n) if n else F(0)
def proposal(u,y):
    a=[round(GAIN*max(0,signed(u,v))) for v in y]
    return normalize([(p+PUSH*q)**2 for p,q in zip(a,SEED)])
def direct(w,y):
    packet(w)
    need(y.shape==(5,26) and abs(y).max()<MAX)
    return np.asarray(w,dtype=np.int64)@y
def improve(pair,w):
    u,y=pair
    a,b=signed(u,direct(SEED,y)),signed(u,direct(w,y))
    return b>a and b>0
def far(w):return abs(offset(w))>=F(3,2)
def edit(s,key):
    w=proposal(*s[key])
    v=w if improve(s[key],w) and improve(s["reset"],w) else SEED
    return w,(v if far(v) else SEED),v
def direction(pair,w):
    u,y=pair
    v=direct(w,y)
    d=centered(u,v)
    return int(d>0)-int(d<0)

def assemble(w):
    packet(w)
    C=native["kernel"]["Code"]
    op=C("blend",5)
    v=op.value(0)
    for j,b in enumerate(w):
        x=op.checked(j,2*MAX)
        v=op.add(v,op.mul(x,op.value(b)))
    s="hia-asm.v1 hepta.hia.program.v8 av_tap\nexports(blend)\n"+op.finish(v)
    return s.encode("ascii")
class Compiler:
    def __init__(self,tools,hepta,work):
        sys.path.insert(0,str(tools.resolve()))
        from hcsn.leased_stem_20261230 import hia_kernel as k
        need(sha(Path(k.__file__).read_bytes())=="1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
        self.asm,self.native,_=k._compiler(hepta)
        self.work=work
        self.serial=0
        self.seed=self.make(SEED)
        self.current=self.seed
        self.clear()
    def clear(self):
        need(self.current is self.seed)
        self.trials=self.calls=self.noop=self.rollback=self.commits=self.undo=0
        self.ledger=hashlib.sha256()
    def make(self,w):
        self.serial+=1
        src=assemble(w)
        prog=self.asm.assemble_program(src.decode("ascii"),source_name="av_tap.hepta")
        with tempfile.TemporaryDirectory(dir=self.work)as folder:
            path=Path(folder)/("tap%d.so"%self.serial)
            d=self.native.build_program_machine(prog.as_dict(),path)
            need(d["ok"]and sha(path.read_bytes())==d["artifact_sha256"])
            need(d["implementation_sha256"]==native["receipt"]["implementation_sha256"])
            f=ct.CDLL(str(path.resolve())).blend
            f.argtypes=[ct.c_uint64]*5
            f.restype=ct.c_uint64
            return w,f,bytes.fromhex(sha(src)+d["machine_text_sha256"])
    def blend(self,z):
        w,fn,_=self.current
        target=direct(w,z)
        out=np.array([int(fn(*map(int,col+MAX)))-MAX*sum(w)for col in z.T],np.int64)
        need(np.array_equal(target,out))
        self.calls+=len(out)
        return out
    def execute(self,s,q):
        need(self.current is self.seed)
        w=proposal(*s["clock"])
        self.trials+=1
        self.current=self.make(w) if w!=SEED else self.seed
        self.noop+=int(w==SEED)
        self.ledger.update(self.current[2])
        def gain(k):
            u,y=s[k]
            score=signed(u,self.blend(y))
            return score>0 and score>signed(u,y[2])
        ok=all([gain(k) for k in ("clock","reset")]) and far(w)
        if ok:self.commits+=1
        else:
            self.rollback+=int(w!=SEED)
            self.current=self.seed
        field=self.current[0]
        self.ledger.update(self.current[2])
        u,y=q["clock"]
        d=centered(u,self.blend(y))
        self.current=self.seed
        self.undo+=int(ok)
        need(np.array_equal(self.blend(y),y[2]))
        return field,int(d>0)-int(d<0)
    def report(self):
        need(self.current is self.seed and self.trials==self.noop+self.rollback+self.undo and self.commits==self.undo)
        need(self.calls==4*26*self.trials)
        return dict(attempts=self.trials,no_change=self.noop,reverted=self.rollback,edited=self.commits,
               restored=self.undo,calls=self.calls,initial=self.seed[2].hex(),digest=self.ledger.hexdigest())

ARMS=("main","cold","ungated","loose","wrong","reset","ewma","level","linear","carry","cold_reset")
def infer(support,query,compiler=None):
    s,q=views(support,True),views(query,False)
    fields={k:edit(s,k)for k in HEADS}
    proposal,w,loose=fields["clock"]
    output=dict(main=(w,direction(q["clock"],w)),cold=(SEED,direction(q["clock"],SEED)),
                ungated=(proposal,direction(q["clock"],proposal)),loose=(loose,direction(q["clock"],loose)),wrong=(w[::-1],direction(q["clock"],w[::-1])))
    for key in HEADS[1:]:
        v=fields[key][1]
        output[key]=v,direction(q[key],v)
    output["carry"]=w,direction(q["reset"],w)
    output["cold_reset"]=SEED,direction(q["reset"],SEED)
    need(tuple(output)==ARMS)
    if compiler is not None:need(compiler.execute(s,q)==output["main"])
    return output
def offset(w):return F(sum(k*q for k,q in zip(AXIS,w)),sum(w))
