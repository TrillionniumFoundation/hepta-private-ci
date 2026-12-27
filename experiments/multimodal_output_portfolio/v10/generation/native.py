"""Evaluate a fitted two-stage controller via HIA checked dot products and the V9 choice core."""
from pathlib import Path
import sys,ctypes,json,hashlib
from tempfile import TemporaryDirectory
from sampling import prepare,cheap,encoders,lock,signature,read,encode,choices,PAIRS,np,live
from sensors import TE,observation
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/"v9"))
from check_hia_choice import build
from hia_choice import BOUND,RESERVES

S=2**24
CHUNK=6
LIMIT=2**30-1


def source():
    names=[f"{a}{i}" for a in ("x","w") for i in range(CHUNK)]
    args=",".join(a+":i64" for a in names)
    code=["hia-asm.v1 hepta.hia.program.v8 continuation_dot6_v1","exports(dot6)",
          f"fn dot6({args}) -> (i64) effects(trap) entry(entry)",f"block entry({args})",
          '  s0:i64 = const() {"value":0}']
    for i in range(CHUNK):
        code.extend([f"  m{i}:i64 = int.mul.checked(x{i},w{i})",
                     f"  s{i+1}:i64 = int.add.checked(s{i},m{i})"])
    return ("\n".join(code+[f"  ret(s{CHUNK})","end",""])).encode()


def native(backend,folder,info):
    chooser=build(backend,folder,info)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import execute_program
    from hepta.hia_program_native import build_program_machine
    src=(ROOT/"dot6.hia").read_bytes()
    assert src==source()
    program=assemble_program(src)
    artifact=folder/"dot6.so"
    record=build_program_machine(program,artifact,linker="ld")
    claims=record["claims"]
    assert claims["direct_machine_code"] and claims["standalone_core_reverified"] and not claims["fallback_used"]
    assert hashlib.sha256(artifact.read_bytes()).hexdigest()==record["artifact_sha256"]
    info["dot6"]={k:record[k] for k in ("target","machine_text_bytes","artifact_sha256","core_sha256")}
    info["dot6"]["source_sha256"]=hashlib.sha256(src).hexdigest()
    fn=ctypes.CDLL(str(artifact)).dot6
    fn.argtypes=[ctypes.c_int64]*(2*CHUNK)
    fn.restype=ctypes.c_int64
    examples=[[a]*6+[b]*6 for a in (0,LIMIT,-LIMIT) for b in (0,LIMIT,-LIMIT)]
    for ex in examples:
        assert execute_program(program,"dot6",ex)["values"]==[fn(*ex)]==[6*ex[0]*ex[-1]]
    info["dot6"]["vm"]=len(examples)
    return fn,chooser


def quant(x):
    vals=np.rint(x*S)
    if not np.all(np.isfinite(vals)) or np.any(abs(vals)>LIMIT):
        raise ValueError("fixed point outside range")
    return vals.astype(np.int64)


def decide(features,model,i,dot,chooser,measure):
    c,sd,w,b=model
    x=np.r_[(features[0]-c)/sd,1.]
    w=np.vstack([w,b])
    extra=(-len(x))%CHUNK
    xx=np.pad(quant(x),(0,extra)).reshape(-1,CHUNK).tolist()
    ww=np.pad(quant(w),((0,extra),(0,0))).T.reshape(len(b),-1,CHUNK).tolist()
    raw=[sum(dot(*a,*z) for a,z in zip(xx,col,strict=True)) for col in ww]
    measure["dots"]+=len(xx)*len(b)
    truth=read(model,features)[0]
    err=np.max(np.abs(truth-np.array(raw)/S**2))
    measure["max_abs"]=max(measure["max_abs"],float(err))
    bound=(abs(x).sum()+abs(w).sum(0).max())/(2*S)+len(x)/(4*S**2)
    assert err<=bound+1.e-12
    gap=sorted(raw)[1]-min(raw)
    if gap<=2*(bound+1.e-12)*S**2:
        measure["near_tie"]+=1
    # Initially all four heads are legal. The second step omits the first head.
    legal=[j for j in range(4) if j!=i]
    depth=int(i is not None)
    assert len(raw)==len(legal) and max(map(abs,raw))<BOUND
    row=[depth,RESERVES[depth],sum(1<<j for j in legal),-BOUND]
    for j in range(4):
        row.extend([-int(raw[legal.index(j)]) if j in legal else 0,0])
    margin,action=divmod(chooser(row),8)
    assert margin==gap
    k=action-1
    assert k==legal[int(np.argmin(raw))]
    measure["switches"]+=int(k!=legal[int(np.argmin(truth))])
    return k


def run(backend):
    meta={}
    with TemporaryDirectory() as td:
        fn,pick=native(backend,Path(td),meta)
        tr,sites,_=prepare("fit")
        enc=encoders(tr[-1])
        policy=lock(enc,prepare("policy",sites)[0][-1],prepare("dev",sites)[0][-1])["ndu"]["ctl"]
        _,a,b=policy
        revised=json.loads((ROOT/"revised.json").read_text())
        for split in ("example","test","shift"):
            m=dict(dots=0,switches=0,near_tie=0,max_abs=0.,requests=0,mismatch=0)
            meta[split]=m
            h=hashlib.sha256()
            packets=([observation(y,40000000+k) for k,y in enumerate(TE)] if split=="example"
                     else prepare(split,sites)[2])
            for k,packet in enumerate(packets):
                s=np.stack([read(enc[0][j],cheap(packet,j,3,sites)[None])[0] for j in range(4)])[None]
                i=decide(signature(s),a,None,fn,pick,m)
                u=read(enc[1][i],encode(packet,i,True)[None])
                j=decide(signature(s,i,u),b[i],i,fn,pick,m)
                s[0,i]=u[0]
                s[0,j]=read(enc[1][j],encode(packet,j,True)[None])[0]
                code=s[0].argmax(1)
                y,_,actions=live(packet,sites,enc,policy)
                m["mismatch"]+=int(actions!=(i,j) or not np.array_equal(code,y))
                if split=="example":
                    assert revised[k]["reads"]==list(actions) and revised[k]["inferred"]==list(y)
                h.update(bytes([i,j])+bytes(code.tolist()))
                m["requests"]+=1
            m["sha256"]=h.hexdigest()
    return meta


if __name__=="__main__":
    if sys.argv[1]=="emit":
        sys.stdout.buffer.write(source())
    else:
        print(json.dumps(run(Path(sys.argv[1])),indent=2))
