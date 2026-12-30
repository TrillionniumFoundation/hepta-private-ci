"""Eight bipolar evidence bits to an actual HIA v8 native module, plus full-domain checks."""
import ctypes as ct
import json,sys,tempfile
from pathlib import Path
from data import HERE,pack,digest,check
from head import W

BIND=int(digest((HERE/'WEIGHTS.json').read_bytes())[:8],16)
def program():
    ops=[]
    memo={}
    def emit(op,*args,value=None):
        k=op,args,value
        if k not in memo:
            t="bool" if op.startswith(("compare.","bool.")) else "u32"
            v="v"+str(len(ops))
            ops.append(dict(op=op,args=list(args),attrs={} if value is None else {"value":value},
                            out=[dict(name=v,type=t)]))
            memo[k]=v
        return memo[k]
    c=lambda v: emit("const",value=v)
    z=c(0)
    valid=emit("bool.and",emit("compare.eq","tag",c(BIND)),emit("compare.lt","word",c(256)))
    total=c(W["bias"])
    for j,w in enumerate(W["weights"]):
        is_off=emit("compare.eq",emit("bit.and","word",c(1<<j)),z)
        op="int.add.checked" if w>0 else "int.sub.checked"
        total=emit("select",is_off,total,emit(op,total,c(abs(w))))
    value=emit("select",valid,total,z)
    check(len(ops)<=64,"portable HIA length")
    params=[dict(name=v,type="u32") for v in ("tag","word")]
    block=dict(id="entry",params=params,ops=ops,term=dict(op="ret",values=[value]))
    return dict(schema="hepta.hia.program.v8",module="semantic_v2",
        functions=[dict(name="score",params=params,returns=["u32"],effects=["trap"],entry="entry",blocks=[block])])

def compile_native(deps):
    sys.path.insert(0,str(HERE.parent/"action_native"))
    from probe import prepare
    p,n=prepare(Path(deps).resolve())
    source=pack(program())
    check((HERE/"ROLE.hia.json").read_bytes()==source+b"\n","HIA drift")
    seen=[]
    with tempfile.TemporaryDirectory() as tmp:
        for index in range(2):
            core=p.verify_program(source)
            code=n.emit_program_machine(core)
            so=Path(tmp)/("check"+str(index)+".so")
            n.compile_program_machine(code,program=core,output=so,linker="ld")
            seen.append((code.sha256,digest(so.read_bytes())))
        check(seen[0]==seen[1],"compiler drift")
        lib=ct.CDLL(str(so))
        fn=lib.score
        fn.argtypes=[ct.c_uint32]*2
        fn.restype=ct.c_uint32
        table=[]
        for word in range(256):
            expected=W["bias"]+sum(w for i,w in enumerate(W["weights"]) if word&(1<<i))
            check(fn(BIND,word)==expected,"word")
            check(fn(BIND^1,word)==0 and fn(BIND,word+256)==0,"invalid binding")
            table.append(expected)
        def score(bits):
            check(type(bits) is int and 0<=bits<256,"word outside domain")
            v=int(fn(BIND,bits))
            check(v==table[bits],"native mismatch")
            return v-W["bias"]
        return score,dict(tag=BIND,words=len(table),invalid=512,object=seen[0][0],elf=seen[0][1],
                          table=digest(pack(table)),core=digest(source),repeat=True,
                          threshold_crossings=sum(v-W["bias"]>=W["threshold"] for v in table))

if __name__=="__main__":
    print(json.dumps(compile_native(sys.argv[1])[1],indent=2))
