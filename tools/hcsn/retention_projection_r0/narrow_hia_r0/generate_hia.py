"""Construct the bounded u64 retention Core; never assemble or execute it."""
import hashlib
import json
from pathlib import Path
from source_builder import Function

MIN_BITS=0x3F80000000000000
MAX_BITS=0x3FEFC00000000000
ONE_BITS=0x3FF0000000000000
D=1<<59

def div(f,a,b):
    return f.calc("int.div.checked",a,b)

def numerator():
    f=Function("retention_numerator",[("bits","u64")],["u64"],effects=("trap",))
    bits=f.env["bits"]
    exponent=f.calc("int.shr.checked",bits,f.c(52))
    fraction=f.calc("int.rem.checked",bits,f.c(1<<52))
    mantissa=f.add(fraction,f.c(1<<52))
    shift=f.sub(exponent,f.c(1016))
    f.ret(f.calc("int.shl.checked",mantissa,shift))
    return f

def entry():
    f=Function("f0",[("src","readbuf"),("out","mutbuf"),("work","mutbuf")],["u32"])
    e=f.env
    tests=[f.cmp("eq",f.op("buffer.len",(e[k],),"usize"),f.c(n,"usize"))
           for k,n in (("src",40),("out",96),("work",0))]
    e=f.guard(f.both(*tests))
    magic,version,p,c,d=[f.load(e["src"],i) for i in (0,8,16,24,32)]
    valid=f.both(f.cmp("eq",magic,f.c(int.from_bytes(b"RETAIN01","little"))),
                 f.cmp("eq",version,f.c(1)),f.cmp("ge",p,f.c(MIN_BITS)),
                 f.cmp("le",p,f.c(MAX_BITS)),f.cmp("le",c,f.c(ONE_BITS)),
                 f.cmp("ge",d,f.c(2)),f.cmp("le",d,f.c((1<<32)-1)))
    f.env.update(p=p,c=c,d=d)
    e=f.guard(valid)
    pn=f.call("retention_numerator",[e["p"]])
    lower=f.sub(pn,div(f,pn,e["d"]))
    upper=f.add(pn,div(f,f.sub(f.c(D),pn),e["d"]))
    shared=[("out","mutbuf"),("p","u64"),("c","u64"),("d","u64"),
            ("lower","u64"),("upper","u64")]
    loop=shared+[("lo","u64"),("hi","u64"),("count","u64")]
    f.jump("lower_loop",[e["out"],e["p"],e["c"],e["d"],lower,upper,
                         f.c(MIN_BITS),e["p"],f.c(0)])
    e=f.block("lower_loop",loop)
    f.branch(f.cmp("lt",e["lo"],e["hi"]),"lower_guard",list(e.values()),
             "lower_done",list(e.values()))
    e=f.block("lower_guard",loop)
    f.branch(f.cmp("lt",e["count"],f.c(55)),"lower_step",list(e.values()),"budget_bad")
    e=f.block("lower_step",loop)
    middle=f.add(e["lo"],div(f,f.sub(e["hi"],e["lo"]),f.c(2)))
    ge=f.cmp("ge",f.call("retention_numerator",[middle]),e["lower"])
    lo=f.choose(ge,e["lo"],f.add(middle,f.c(1)))
    hi=f.choose(ge,middle,e["hi"])
    count=f.add(e["count"],f.c(1))
    f.jump("lower_loop",[e[k] for k,_ in shared]+[lo,hi,count])
    e=f.block("lower_done",loop)
    upper_loop=shared+[("minimum","u64"),("lo","u64"),("hi","u64"),("count","u64")]
    f.jump("upper_loop",[e[k] for k,_ in shared]+[e["lo"],e["p"],f.c(MAX_BITS),e["count"]])
    e=f.block("upper_loop",upper_loop)
    f.branch(f.cmp("lt",e["lo"],e["hi"]),"upper_guard",list(e.values()),
             "publish",list(e.values()))
    e=f.block("upper_guard",upper_loop)
    f.branch(f.cmp("lt",e["count"],f.c(110)),"upper_step",list(e.values()),"budget_bad")
    e=f.block("upper_step",upper_loop)
    middle=f.add(e["lo"],div(f,f.add(f.sub(e["hi"],e["lo"]),f.c(1)),f.c(2)))
    le=f.cmp("le",f.call("retention_numerator",[middle]),e["upper"])
    lo=f.choose(le,middle,e["lo"])
    hi=f.choose(le,e["hi"],f.sub(middle,f.c(1)))
    count=f.add(e["count"],f.c(1))
    f.jump("upper_loop",[e[k] for k,_ in shared]+[e["minimum"],lo,hi,count])
    e=f.block("publish",upper_loop)
    selected=f.choose(f.cmp("lt",e["c"],e["minimum"]),e["minimum"],e["c"])
    selected=f.choose(f.cmp("gt",selected,e["lo"]),e["lo"],selected)
    words=[f.c(int.from_bytes(b"RETOUT01","little")),f.c(1),e["p"],e["c"],
           selected,e["minimum"],e["lo"],f.sub(e["d"],f.c(1)),e["d"],
           e["lower"],e["upper"],e["count"]]
    for index,word in enumerate(words):
        f.store(e["out"],8*index,word)
    f.ret(f.c(96,"u32"))
    f.block("bad",[])
    f.ret(f.c(0xFFFFFFFF,"u32"))
    f.block("budget_bad",[])
    f.ret(f.c(0xFFFFFFFC,"u32"))
    return f

def construct():
    functions=[entry(),numerator()]
    raw=("hia-asm.v1 hepta.hia.program.v9 bernoulli_retention_narrow\n"
         +"".join(f.finish() for f in functions)).encode()
    graph={"functions":len(functions),"blocks":sum(len(f.blocks) for f in functions),
           "operations_and_terminators":sum(len(b["ops"])+1 for f in functions for b in f.blocks)}
    return raw,graph

if __name__=="__main__":
    raw,graph=construct()
    path=Path(__file__).resolve().parent/"bernoulli_retention_narrow.hepta"
    with path.open("xb") as handle:handle.write(raw)
    print(json.dumps({"source":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                      "graph":graph,"HIA_assemble_verify_compile_VM_native_calls":0},sort_keys=True))
