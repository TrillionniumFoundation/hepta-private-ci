"""HIA program v9 on the exact serialized Q23 head. CPU only, public synthetic inputs."""
import pathlib,hashlib,sys,json,os,math,runpy,argparse
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
import numpy as np
from pathlib import Path
def check(x,msg="validation"):
    if not x:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def deps(path):
    path=path.resolve()
    m=(path/"compiler.json").read_bytes()
    check(sha(m)=="71174089ce4283d112b10fb003731d53a002ee6311a1b4a884063d18683bb13f")
    spec=json.loads(m)
    check(spec["commit"]=="632c7a928a762b2de842fed56f4d658ad07ff675"and len(spec["files"])==32)
    base=path/"deps"
    for name,oid in spec["files"].items():
        src=base/name
        check(src.resolve()==src and src.is_file()and not src.is_symlink())
        b=src.read_bytes()
        check(hashlib.sha1(("blob %d\0"%len(b)).encode()+b).hexdigest()==oid)
    found={x.relative_to(base).as_posix()for x in base.rglob("*")if x.is_file()}
    check(found==set(spec["files"]),"compiler folder")
    sys.path.insert(0,str(base))
    return spec["commit"]
Q=1<<23
V=1<<20

def run(path):
    comp=deps(path)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program,_Machine
    root=Path(__file__).resolve().parent
    raw=(root/"history_rls_head_q23.i32").read_bytes()
    parser=root/"history_rls_head_q23.py"
    check(sha(parser.read_bytes())=="81b87ed56c1782d0e84db2b5832a40e9a6b9675131445ecdf4c859627b560feb")
    lib=runpy.run_path(str(parser))
    sources=lib["unpack"](raw)
    asm=(root/"history_rls_q23.hepta").read_bytes()
    check(sha(asm)=="fdc4e55bc08853748fc74a60ba945e2c61a6e2aeccbea286fc82af13ee16df04")
    p=assemble_program(asm.decode("ascii"))
    public=0;calls=0;budget=0;machine=None
    def fast(name,*args):
        nonlocal calls,budget,machine
        if machine is None or machine.steps>=999000:
            if machine is not None:budget+=machine.steps
            machine=_Machine(p,1_000_000,4096,None,256)
        calls+=1
        return machine.invoke(machine.functions[name],args)[0]
    cases=[("center",[100,-103],203),("mac8",list(range(17)),744),("merge",[1,-2,4],3)]
    for v in [0,1,10000,10201,2**20-1,2**20,2**20+1,2**59-1]:
        cases.append(("norm",[v],math.isqrt(v)))
    cases.extend([("norm",[-1],0),("norm",[2**59],0),("norm",[2**59+1],0),("norm",[2**59+11],0),("norm",[2**59+12],0)])
    for v in [-Q-1,-Q,-Q//2,-Q//2+1,-1,0,1,Q//2-1,Q//2,Q,Q+1]:
        expected=(1 if v>=0 else -1)*((abs(v)+Q//2)//Q)
        cases.append(("logit",[v,-5],expected-5))
    for v in [-3,-1,0,1,3]:
        cases.append(("activation",[v,2*Q],(1 if v>=0 else -1)*((abs(v)+1)//2)))
    for name,args,expected in cases:
        check(execute_program(p,name,args)["result"]==expected)
        check(fast(name,*args)==expected)
        public+=1
    def dot(x,w):
        result=0
        for i in range(0,96,8):
            args=[result]
            for h in range(i,i+8):args.extend((x[h],w[h]))
            result=fast("mac8",*args)
        return result
    def score(x,h):
        c,W,b=h
        if len(x)!=96 or any(abs(t)>=32*V for t in x):return None
        z=[fast("center",t,u)for t,u in zip(x,c.tolist())]
        d=fast("norm",dot(z,z))
        if d<=100:return None
        a=[fast("activation",t,d)for t in z]
        check(max(map(abs,a))<2*Q)
        return [fast("logit",dot(a,w),int(v))for w,v in zip(W.T.tolist(),b)]
    def fuse(xs,heads):
        t=[score(x,h)for x,h in zip(xs,heads)]
        check(all(q is not None for q in t))
        return np.asarray([fast("merge",*row)for row in zip(*t)],dtype=np.int64)
    rng=np.random.default_rng(83573)
    n=16
    samples=[rng.integers(-V,V,size=(n,96),dtype=np.int64)for _ in range(3)]
    rejected=0
    for x,h in zip(samples,sources):
        c=h[0]
        x[0]=0;x[1]=32*V-1;x[2]=1-32*V
        x[3,::2]=32*V-1;x[3,1::2]=1-32*V
        x[4]=c;x[4,0]+=101
        for v in [c,c+np.eye(1,96,dtype=np.int64)[0]*100,np.full(96,32*V,dtype=np.int64)]:
            check(score(v.tolist(),h)is None)
            rejected+=1
    ref=sum(lib["apply"](x.astype(float)/V,h)[0]for x,h in zip(samples,sources))
    inputs=[[x[i].tolist()for x in samples]for i in range(n)]
    actual=np.stack([fuse(xs,sources)for xs in inputs])
    check(np.array_equal(actual,ref))
    heads=sources
    edits=[]
    for s in range(6):
        heads=lib["edit"](heads,s,1)
        sl=slice(s*6,s*6+6)
        expect=actual[8].copy()if s==0 else expect.copy()
        expect[sl]=np.roll(expect[sl],1)
        got=fuse(inputs[8],heads)
        check(np.array_equal(got,expect))
        edits.append(sha(lib["wire"](heads)))
    for s in reversed(range(6)):heads=lib["edit"](heads,s,-1)
    check(lib["wire"](heads)==raw)
    return dict(compiler=comp,program_sha256=sha(asm),weight_sha256=sha(raw),public_scalar_checks=public,
                checked_vm_calls=calls,checked_vm_ticks=budget+machine.steps,base_rows=n,base_scores=n*72,
                invalid_branch_inputs_rejected=rejected,post_edit_scores=len(edits)*72,
                edit_file_sha256=edits,byte_recovery=True,
                output_le_i64_sha256=sha(actual.astype("<i8").tobytes()))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("compiler_root",type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.compiler_root),sort_keys=True,separators=(",",":")))
