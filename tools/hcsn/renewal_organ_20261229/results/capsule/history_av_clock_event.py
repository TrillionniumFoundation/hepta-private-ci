"""Native HCSN audiovisual event transducer. Range-limited public research read on explicit request."""
import argparse,ctypes as ct,hashlib,importlib.util,itertools,json,math,os,runpy,struct,sys
from fractions import Fraction as F
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT=Path(__file__).resolve().parent
PROGRAM="0252809b5da76a8762c70ca9330b0450abaa76735fe14f5f13280ba7ba27ac16"
OBJECT="9f132dd209c4e6fba83e1c89e34a263e4a445f32c622ad4424630bb9b22db06c"
TEXT="7d7dd06ccce08649e2e48f87b6ea3b293cfa24a39a8a548cf663dd781de41373"
SRC="b5619b8ed87548d328dff28f42c499bd3f6ad601bc30510b2c3f9358e1019b0b"
MODEL="028d51aae704badfff943ad3409e749bc4e12e67a79254efa78a8ae1187f8982"
PREVIOUS="0352fd2e28c3ff1e21d3350c08e9d0b2e2a0528168d98ee747d9543144009c2d"
FIT="f48e012e450f82e82c6bb844098de5a02f5e672be20691b6b71a37de47352c5e"
ARMS=("main","reset","ewma","prior","no_delay","uniform","warp_turn","warp_fine","warp_rank","reverse","phase")
ENDPOINTS=("chance","reset","ewma","prior")
HOLD=756610293241

def need(ok):
    if not ok:raise ValueError("frozen clock experiment")

def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,digest):
    need(p.is_file() and not p.is_symlink())
    b=p.read_bytes()
    need(sha(b)==digest)
    return b

def local(name,digest):
    p=ROOT/name
    read(p,digest)
    spec=importlib.util.spec_from_file_location(p.stem,p)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

model=local("history_av_clock.py",MODEL)
previous=local("history_av_repeated.py",PREVIOUS)
src=local("history_av_clock_source.py",SRC)

def compile_native(tools,hepta,terminal,dest):
    need(not dest.is_symlink() and not dest.exists())
    src=read(terminal,PROGRAM)
    sys.path.insert(0,str(tools.resolve()))
    from hcsn.leased_stem_20261230 import hia_kernel as k
    read(Path(k.__file__),"1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
    asm,native,_=k._compiler(hepta)
    a=asm.assemble_program(src.decode("ascii"),source_name="terminal24.hepta")
    info=native.build_program_machine(a.as_dict(),dest.resolve())
    need(info["ok"] and info["artifact_sha256"]==OBJECT and info["machine_text_sha256"]==TEXT)
    read(dest,OBJECT)
    print(OBJECT,TEXT)

def weights(path,emit=False):
    z=json.loads(read(ROOT/"history_av_clock_fit.json",FIT))
    need(z["source"]==MODEL)
    chosen=[]
    for arm in ("hcsn","ewma"):
        w,t,e,a=z["selection"][arm]["best"]["params"]
        chosen.append([*w,t,e,a])
    packet=np.array(chosen,dtype=np.int8).tobytes()
    if emit:path.open("xb").write(packet)
    both=np.frombuffer(read(path,sha(packet)),np.int8).reshape(2,8).tolist()
    need(both==[[0,0,0,1,0,1,0,0]]*2)
    return [(p[:5],*p[5:]) for p in both]

def real(u):return struct.unpack("<d",struct.pack("<Q",u))[0]

class Native:
    """All signed input, neutral hold and paired-state updates use the sealed HIA transducer."""
    def __init__(self,lib):
        read(lib,OBJECT)
        m=ct.CDLL(str(lib.resolve()))
        for n,k in (("lane_a",4),("lane_b",4),("delta",2),("prior24",4),("linear24",4),("cubic24",4)):
            f=getattr(m,n)
            f.argtypes=[ct.c_uint64]*k
            f.restype=ct.c_uint64
        self.m=m
        self.ticks=self.reads=0

    def sequence(self,symbols):
        m=self.m
        b=a=[0x3fe0000000000000]*4
        for symbol in symbols:
            x=int(symbol)+1
            need(0<=x<=2)
            b=[m.lane_b(j,x,b[j],a[j]) for j in range(4)]
            a=[m.lane_a(j,x,b[j],a[j]) for j in range(4)]
            u=(m.delta(b[0],b[1]),m.delta(a[0],a[1]),m.delta(b[2],b[3]),m.delta(a[2],a[3]))
            self.ticks+=1
            self.reads+=3
            yield (real(m.prior24(*u)),-4*real(u[1]),4*real(u[2]),4*real(m.linear24(*u)),real(m.cubic24(*u)))

    def fields(self,s):
        need(s.shape==(1,21,4,3))
        rows=[list(self.sequence(seq)) for seq in s.transpose(0,2,3,1).reshape(-1,21)]
        z=model.quant(np.array(rows).reshape(1,4,3,21,5).transpose(0,3,1,2,4))
        need(np.array_equal(z,model.track(s,"hcsn")))
        return z

    def receipt(self):
        return dict(terminal=PROGRAM,object=OBJECT,text=TEXT,steps=self.ticks,heads=self.reads,
                    checked_all_quantized=True)

def dot(h,v,a):
    need(v.shape==a.shape and np.max(abs(v))<2**23 and np.max(abs(a))<2**23)
    x=sum(h.call("pair",i,0,j,0) for i,j in zip(v,a))
    need(x==4*int(v@a))
    return x//4

def signed(h,x,y):
    d=dot(h,x,y)
    m=model.advantage(d,dot(h,x,x),dot(h,y,y))
    return F((d>0)+int(d>=0),2),m

def response(h,p,params):
    x,y=model.apply(p,params)
    return x[0],y[0]

def infer(u,w,h,n,params):
    """Input arrays contain only four time series. No identifiers, reference or duration."""
    s=model.symbols(w[None])
    p=model.pool(n.fields(s))
    eu=model.pool(model.track(s,"ewma"))
    reset=model.pool(model.track(s,"reset"))
    raw=model.pool(n.fields(model.symbols(u[None])))
    a,b=response(h,p,params[0])
    out=dict(main=signed(h,a,b),reset=signed(h,*response(h,reset,params[0])),
        ewma=signed(h,*response(h,eu,params[1])),uniform=signed(h,*response(h,raw,params[0])),
        prior=signed(h,*response(h,p,([1,0,0,0,0],1,0,0))),
        no_delay=signed(h,*response(h,p,(params[0][0],0,0,0))),reverse=signed(h,a,b[::-1]))
    pulse=s[0].sum(-1)
    turn=pulse[3:]-pulse[:-3]
    centered=6*turn-np.repeat(turn.reshape(3,6,4).sum(axis=1),6,axis=0)
    for k,z in (("warp_turn",turn),("warp_fine",centered),("warp_rank",previous.centered(w))):
        out[k]=signed(h,z[:,0]-z[:,1],z[:,2]-z[:,3])
    scores=[signed(h,a,np.roll(b,i)) for i in range(1,21)]
    out["phase"]=tuple(sum(v)/20 for v in zip(*scores))
    need(sorted(ARMS)==sorted(out))
    return out

def pair(samples):
    u,w=(np.stack([samples[0][j][0],samples[1][j][0],samples[0][j][1],samples[1][j][1]],1)
          for j in (0,1))
    return u,w

def average(rows):
    return {k:tuple(sum(z)/len(rows) for z in zip(*(r[k] for r in rows))) for k in ARMS}

def summary(group):
    need(len(group)==5 and all(len(x)==2 for x in group))
    people=[average(row) for row in group]
    rates=average(people)
    tests={}
    for key in ENDPOINTS:
        tests[key]={}
        for j in (0,1):
            base=F(1,2) if j==0 else F(0)
            diff=[x["main"][j]-(base if key=="chance" else x[key][j]) for x in people]
            tests[key]["accuracy" if j==0 else "margin"]=dict(up=sum(x>0 for x in diff),
                         down=sum(x<0 for x in diff),flat=sum(x==0 for x in diff),
                         average=float(sum(diff)/len(diff)))
    return dict(people=5,pairs=10,tests=tests,
                rates={k:dict(accuracy=float(ac),margin=float(m)) for k,(ac,m) in rates.items()},
                main_wlt=[sum(row["main"][0]==v for g in group for row in g) for v in (1,0,F(1,2))])

def run_public(args):
    ids=args.blocks
    need(args.output.is_dir() and sorted(set(ids))==ids and set(ids)<=set(range(4)))
    dest={i:args.output/("history_av_clock_%d.json"%i) for i in ids}
    need(not any(p.exists() or p.is_symlink() for p in dest.values()))
    params=weights(ROOT/"history_av_clock.i8")
    reader=src.Data()
    for i in ids:
        h=previous.Hia(args.deps)
        n=Native(args.lib)
        reader.seal=hashlib.sha256()
        start=reader.received
        group=[[infer(*pair(take),h,n,params) for take in reader.collect(actor)] for actor in range(5+5*i,10+5*i)]
        model.emit(dest[i],dict(block=i,summary=summary(group),source=reader.receipt(),
            member_request_bytes=reader.received-start,segments=20,hia=h.receipt(),clock=n.receipt(),
            source_sha256=SRC,event=sha(Path(__file__).read_bytes()),weights=sha((ROOT/"history_av_clock.i8").read_bytes())))

def check_power():
    # Conditional sign-test power. Independent non-tied participant signs under the model.
    record={}
    for n in range(1,65):
        m=next(k for k in range(n+2) if 80*sum(math.comb(n,j) for j in range(k,n+1))<=2**n)
        probs={}
        for z in (70,75,80,85,90):
            p=sum(math.comb(n,j)*z**j*(100-z)**(n-j) for j in range(m,n+1))
            probs[str(z)]=float(F(p,100**n))
        record[n]=dict(min_wins=m if m<=n else None,power=probs)
    return dict(chance_min=7,all_20=record[20],grid={k:v for k,v in record.items() if 7<=k<=20},
        first_80={k:next(i for i in record if record[i]["power"][k]>=.8) for k in probs})

def controls(args):
    params=weights(ROOT/"history_av_clock.i8",args.emit)
    h=previous.Hia(args.deps)
    n=Native(args.lib)
    rng=np.random.default_rng(3904899192)
    for j in range(12):
        z=rng.integers(0,(3,8,256)[j%3],size=(24,4),dtype=np.int64)
        a=infer(z,z,h,n,params)
        y=z[:,[0,1,3,2]]
        b=infer(y,y,h,n,params)
        c=infer(z*z+np.arange(4),z*z+np.arange(4),h,n,params)
        for key in ARMS:
            need(a[key]==c[key] and a[key][1]==-b[key][1] and a[key][0]+b[key][0]==1)
        old=previous.evaluate(z,h)
        for k,v in (("warp_turn","unprojected"),("warp_fine","fine"),("warp_rank","static")):
            need(float(a[k][0])==old[v])
    flat=np.full((24,4),2**38,np.int64)
    ties=infer(flat,flat,h,n,params)
    need(all(u==(F(1,2),0) for u in ties.values()))
    need(summary([[ties,ties]]*5)["tests"]["chance"]["accuracy"]["flat"]==5)
    held=model.synthetic(HOLD,512,True)
    diagnostics={}
    for name,x in held.items():
        inputs=model.symbols(x)
        z={}
        decisions={}
        for key,kind in (("main","hcsn"),("reset","reset"),("ewma","ewma"),("prior","hcsn")):
            r=params[0] if key in ("main","reset") else params[1] if key=="ewma" else ([1,0,0,0,0],1,0,0)
            nums=model.score(*model.apply(model.pool(model.track(inputs,kind)),r))
            z[key]=model.evaluate(*nums)
            decisions[key]=np.sign(nums[0])
        z["binary_disagreements"]={k:int((decisions["main"]!=v).sum()) for k,v in decisions.items()}
        diagnostics[name]=z
        # Check actual native execution on a small deterministic subset of each law.
        for item in x[:2]:
            out=infer(item,item,h,n,params)
            need(out["main"]==out["uniform"])
    model.emit(args.output,dict(controls=12,constant_ties=True,reverse=True,invariant=True,
                reference_controls=True,synthetic_only=True,power=check_power(),label_free=True,
                hia=h.receipt(),clock=n.receipt(),params=params,held=diagnostics,held_seed=HOLD,
                event=sha(Path(__file__).read_bytes()),source_sha256=SRC,
                weights_sha256=sha((ROOT/"history_av_clock.i8").read_bytes())))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("compile","control","public"))
    for opt in ("tools","hepta","terminal","deps","lib","output"):
        p.add_argument("--"+opt,type=Path)
    p.add_argument("--blocks",nargs="+",type=int,default=[0,1,2,3])
    p.add_argument("--emit",action="store_true")
    args=p.parse_args()
    if args.mode=="compile":compile_native(args.tools,args.hepta,args.terminal,args.lib)
    elif args.mode=="control":controls(args)
    else:run_public(args)
