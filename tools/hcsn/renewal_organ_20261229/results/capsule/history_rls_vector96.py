"""HIA vector admission, actual weight mutation and independent CPU checks."""
import os,argparse,hashlib,json,runpy,sys
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["OPENBLAS_NUM_THREADS"]="1"
from pathlib import Path
import numpy as np
def check(x,msg='verification'):
    if not x:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def library(name,digest):
    p=Path(__file__).with_name(name)
    check(sha(p.read_bytes())==digest)
    return runpy.run_path(str(p))
"""Generate a scalar-ABI HIA v9 program. The 96 lanes are statically unrolled."""
def vector_program():
    out=["hia-asm.v1 hepta.hia.program.v9 hcsn_vector96"]
    def seq(p,n=96):return [p+str(k)for k in range(n)]
    def arg(xs):return ",".join(x+":i64"for x in xs)
    def block(n,xs):out.append("block "+n+"("+arg(xs)+")")
    def op(s):out.append("  "+s)
    def fn(n,xs,count):
        out.append("fn "+n+"("+arg(xs)+") -> ("+",".join(["i64"]*count)+") effects(trap) entry(start)")
        block("start",xs)
    def end():out.append("end")
    def ret(v):op("ret("+",".join(v)+")")
    def const(v):
        x="v"+str(len(out))
        op(x+':i64 = const() {"value":'+str(v)+'}')
        return x
    def expr(t,kind,*args):
        x="v"+str(len(out))
        op(x+":"+t+" = "+kind+"("+",".join(args)+")")
        return x
    def math(f,x,y):return expr("i64","int."+f+".checked",x,y)
    def cmp(x,y):return expr("bool","compare.lt",x,y)
    def choose(c,x,y):return expr("i64","select",c,x,y)
    def mul(x,y):return math("mul",x,y)
    def add(x,y):return math("add",x,y)
    def sub(x,y):return math("sub",x,y)
    def div(x,y):return math("div",x,y)
    def edge(n,a):return n+"("+",".join(a)+")"
    def branch(c,n,a,m,b):op("branch "+c+" "+edge(n,a)+" "+edge(m,b))
    args=seq("x")+seq("c")
    fn("normalize",args,97)
    lo=const(-(1<<25));hi=const(1<<25)
    ok=None
    for v in args:
        inside=expr("bool","bool.and",cmp(lo,v),cmp(v,hi))
        ok=inside if ok is None else expr("bool","bool.and",ok,inside)
    branch(ok,"center",args,"bad",[])
    block("center",seq("p")+seq("q"))
    zero=const(0);total=zero;z=[]
    for a,b in zip(seq("p"),seq("q")):
        t=sub(a,b);z.append(t);total=add(total,mul(t,t))
    upper=const(1<<30)
    op("jump "+edge("search",[total,zero,upper]+z))
    block("search",["sq","left","right"]+seq("u"))
    two=const(2)
    mid=div(add("left","right"),two)
    large=cmp("sq",mul(mid,mid))
    l=choose(large,"left",mid);r=choose(large,mid,"right")
    done=cmp(sub(r,l),two)
    branch(done,"checknorm",[l]+seq("u"),"search",["sq",l,r]+seq("u"))
    block("checknorm",["length"]+seq("e"))
    branch(cmp(const(100),"length"),"scale",["length"]+seq("e"),"bad",[])
    block("scale",["norm"]+seq("z"))
    zero=const(0);q=const(1<<23);half=div("norm",const(2));neg=sub(zero,half)
    scaled=[]
    for v in seq("z"):
        signed=choose(cmp(v,zero),neg,half)
        scaled.append(div(add(mul(v,q),signed),"norm"))
    ret(["norm"]+scaled)
    block("bad",[])
    ret([const(0)]*97)
    end()
    fn("score",seq("a")+seq("w")+["bias"],1)
    zero=const(0);s=zero
    for a,w in zip(seq("a"),seq("w")):s=add(s,mul(a,w))
    half=choose(cmp(s,zero),const(-(1<<22)),const(1<<22))
    ret([add(div(add(s,half),const(1<<23)),"bias")])
    end()
    fn("fuse",seq("a",72)+seq("b",72)+seq("c",72),73)
    sums=[add(add(a,b),c)for a,b,c in zip(seq("a",72),seq("b",72),seq("c",72))]
    index=const(0);top=sums[0]
    for i,x in enumerate(sums[1:],1):
        more=cmp(top,x);index=choose(more,const(i),index);top=choose(more,x,top)
    ret([index]+sums)
    end()
    row=seq("r",6)
    fn("cycle",row+["direction"],6)
    reverse=cmp("direction",const(0))
    ret([choose(reverse,row[(i+1)%6],row[(i-1)%6])for i in range(6)])
    end()
    return "\n".join(out)+"\n"

def execute(base,emit):
    kernel=library("history_rls_q23_hia.py","778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
    lib=library("history_rls_head_q23.py","81b87ed56c1782d0e84db2b5832a40e9a6b9675131445ecdf4c859627b560feb")
    compiler=kernel["deps"](base)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program,_Machine
    root=Path(__file__).resolve().parent
    raw=(root/"history_rls_head_q23.i32").read_bytes()
    head=lib["unpack"](raw)
    state=vector_program().encode()
    check(sha(state)=="a35837f65f8c5e2d1be2d681755be665ce225d42b777996617af9538df8fec37")
    p=assemble_program(state.decode())
    if emit:
        with emit.open("xb")as f:f.write(state)
    machine=None;budget=0;calls=0
    def invoke(fn,args):
        nonlocal machine,budget,calls
        if machine is None or machine.steps>995000:
            if machine is not None:budget+=machine.steps
            machine=_Machine(p,1_000_000,4096,None,256)
        calls+=1
        out=machine.invoke(machine.functions[fn],tuple(args))
        return out[0]if len(out)==1 else list(out)
    for f,args in [("normalize",[1]*192),("normalize",[256]*96+[0]*96),("normalize",[2**25]*96+[0]*96),
                   ("score",[2**22]+[0]*95+[1]+[0]*96),("score",[-2**22]+[0]*95+[1]+[0]*96),
                   ("cycle",[0,1,2,3,4,5,-1]),("cycle",[0,1,2,3,4,5,1]),
                   ("fuse",[0]*216),("fuse",list(range(216)))]:
        check(execute_program(p,f,args)["result"]==invoke(f,args))
    V=1<<20;n=16
    rng=np.random.default_rng(83573)
    data=[rng.integers(-V,V,size=(n,96),dtype=np.int64)for _ in range(3)]
    rejected=0
    for x,(c,W,b)in zip(data,head):
        x[0]=0;x[1]=32*V-1;x[2]=1-32*V
        x[3,::2]=32*V-1;x[3,1::2]=1-32*V
        x[4]=c;x[4,0]+=101
        for v in [c,c+np.eye(1,96,dtype=np.int64)[0]*100,np.full(96,32*V,dtype=np.int64),
                  np.full(96,-32*V,dtype=np.int64)]:
            check(invoke("normalize",v.tolist()+c.tolist())==[0]*97)
            rejected+=1
    reference=sum(lib["apply"](x.astype(float)/V,h)[0]for x,h in zip(data,head))
    def score(i):
        inputs=[]
        for x,(c,W,b)in zip(data,head):
            d,*a=invoke("normalize",x[i].tolist()+c.tolist())
            check(d>100)
            for w,bias in zip(W.T.tolist(),b.tolist()):
                inputs.append(invoke("score",a+w+[bias]))
        index,*v=invoke("fuse",inputs)
        check(index==int(np.argmax(v)))
        return v
    actual=np.asarray([score(i)for i in range(n)],dtype=np.int64)
    check(np.array_equal(actual,reference))
    def rotate(s,direction):
        sl=slice(6*s,6*s+6)
        for c,W,b in head:
            for row in list(W)+[b]:
                row[sl]=invoke("cycle",row[sl].tolist()+[direction])
    digests=[]
    oracle=lib["unpack"](raw)
    for s in range(6):
        rotate(s,1)
        oracle=lib["edit"](oracle,s,1)
        packet=lib["wire"](head)
        check(packet==lib["wire"](oracle))
        digests.append(sha(packet))
        sl=slice(6*s,6*s+6)
        reference[:,sl]=np.roll(reference[:,sl],1,axis=1)
        for i in (0,1,2,3,4,8,15):
            check(np.array_equal(score(i),reference[i]))
    for s in reversed(range(6)):rotate(s,-1)
    check(lib["wire"](head)==raw)
    check(np.array_equal(score(8),actual[8]))
    return dict(compiler=compiler,program=sha(state),bytes=len(state),lines=len(state.splitlines()),
                public_entry_comparisons=9,rejected=rejected,bytes_recovered=True,weight=sha(raw),
                base_scores=n*72,after_edits=6*7*72,after_rollback=72,step_sha256=digests,
                integer_output=sha(actual.astype("<i8").tobytes()),vm_calls=calls,vm_ticks=budget+machine.steps)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("compiler_root",type=Path)
    p.add_argument("--emit",type=Path)
    args=p.parse_args()
    print(json.dumps(execute(args.compiler_root,args.emit),sort_keys=True,separators=(",",":")))
