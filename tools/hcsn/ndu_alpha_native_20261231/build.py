"""Emit checked unsigned HIA dot products; a common bias cancels in argmax."""
from pathlib import Path
from ..numeric_belief_native_20261231.build_bayes_q30 import Function, vals


def offset(f,base,index,width):
    return f.calc("add",base,f.calc("mul",index,f.const("usize",width),"usize"),"usize")


def store64():
    f=Function("store64","s:mutbuf p:usize x:u64","u32","write,trap")
    v=f.args
    f.call("store32","u32",v["s"],v["p"],f.cast("u32",v["x"]))
    hi=f.calc("shr",v["x"],f.const("u64",32))
    f.ret(f.call("store32","u32",v["s"],f.calc("add",v["p"],f.const("usize",4),"usize"),f.cast("u32",hi)))
    return f.text()


def kernel():
    f=Function("ndu_alpha_q30","c:readbuf s:mutbuf","u32","read,write,trap")
    v=f.args
    cn,sn=f.op("usize","buffer.len",v["c"]),f.op("usize","buffer.len",v["s"])
    f.branch(f.all(f.cmp("ge",cn,f.const("usize",16)),f.cmp("ge",sn,f.const("usize",16))),
        "header",vals(v,"c s")+[cn,sn],"error10")
    v=f.block("header","c:readbuf s:mutbuf cn:usize sn:usize")
    load=lambda b,p:f.call("load32ro" if b=="c" else "load32rw","u32",v[b],f.const("usize",p))
    cm,d,n,phase=[load("c",p) for p in (0,4,8,12)]
    sm,sd,sn,cursor=[load("s",p) for p in (0,4,8,12)]
    even=f.cmp("eq",f.op("u32","bit.and",d,f.const("u32",1)),f.const("u32",0))
    valid=f.all(f.cmp("eq",cm,f.const("u32",int.from_bytes(b"NAC1","little"))),
        f.cmp("eq",sm,f.const("u32",int.from_bytes(b"NAS1","little"))),
        f.cmp("eq",d,sd),f.cmp("eq",n,sn),even,
        f.cmp("ge",d,f.const("u32",2)),f.cmp("le",d,f.const("u32",128)),
        f.cmp("ge",n,f.const("u32",1)),f.cmp("le",n,f.const("u32",2047)))
    f.branch(valid,"extent",vals(v,"c s")+[f.cast("usize",d),f.cast("usize",n),phase,cursor]+vals(v,"cn sn"),"error10")
    common,names="c:readbuf s:mutbuf d:usize n:usize","c s d n"
    v=f.block("extent",common+" phase:u32 cursor:u32 cn:usize sn:usize")
    count=f.calc("mul",v["d"],v["n"],"usize")
    config_size=offset(f,f.const("usize",16),count,4)
    output_start=offset(f,f.const("usize",16),v["d"],4)
    state_size=offset(f,f.calc("add",output_start,f.const("usize",4),"usize"),v["n"],8)
    f.branch(f.all(f.cmp("eq",v["cn"],config_size),f.cmp("eq",v["sn"],state_size)),
        "clock",vals(v,names+" phase cursor"),"error10")
    v=f.block("clock",common+" phase:u32 cursor:u32")
    first=f.all(f.cmp("eq",v["phase"],f.const("u32",0)),f.cmp("eq",v["cursor"],f.const("u32",0)))
    later=f.all(f.cmp("eq",v["phase"],f.const("u32",1)),f.cmp("gt",v["cursor"],f.const("u32",0)))
    f.branch(f.op("bool","bool.or",first,later),"mass_loop",vals(v,names)+[f.const("usize",0),f.const("u64",0)],"error12")
    mass_fields=common+" i:usize mass:u64"
    v=f.block("mass_loop",mass_fields)
    f.branch(f.cmp("lt",v["i"],v["d"]),"mass_item",vals(v,names+" i mass"),"mass_check",vals(v,names+" mass"))
    v=f.block("mass_item",mass_fields)
    x=f.cast("u64",f.call("load32rw","u32",v["s"],offset(f,f.const("usize",16),v["i"],4)))
    mass=f.calc("add",v["mass"],x)
    valid=f.all(f.cmp("le",x,f.const("u64",1<<30)),f.cmp("le",mass,f.const("u64",1<<30)))
    f.branch(valid,"mass_loop",vals(v,names)+[f.calc("add",v["i"],f.const("usize",1),"usize"),mass],"error11")
    v=f.block("mass_check",common+" mass:u64")
    f.branch(f.cmp("gt",v["mass"],f.calc("sub",f.const("u64",1<<30),f.cast("u64",v["d"]))),
        "coefficient_loop",vals(v,names)+[f.const("usize",0)],"error11")
    v=f.block("coefficient_loop",common+" i:usize")
    f.branch(f.cmp("lt",v["i"],f.calc("mul",v["d"],v["n"],"usize")),
        "coefficient_item",vals(v,names+" i"),"row_loop",vals(v,names)+[f.const("usize",0),f.const("u64",0),f.const("u32",0)])
    v=f.block("coefficient_item",common+" i:usize")
    x=f.call("load32ro","u32",v["c"],offset(f,f.const("usize",16),v["i"],4))
    f.branch(f.cmp("le",x,f.const("u32",1<<28)),"coefficient_loop",vals(v,names)+[f.calc("add",v["i"],f.const("usize",1),"usize")],"error11")
    row_fields,row_names=common+" r:usize best:u64 winner:u32",names+" r best winner"
    v=f.block("row_loop",row_fields)
    f.branch(f.cmp("lt",v["r"],v["n"]),"dot_loop",vals(v,row_names)+[f.const("usize",0),f.const("u64",0)],"finish",vals(v,"s d n winner"))
    dot_fields,dot_names=row_fields+" i:usize score:u64",row_names+" i score"
    v=f.block("dot_loop",dot_fields)
    f.branch(f.cmp("lt",v["i"],v["d"]),"dot_item",vals(v,dot_names),"row_done",vals(v,row_names+" score"))
    v=f.block("dot_item",dot_fields)
    index=f.calc("add",f.calc("mul",v["r"],v["d"],"usize"),v["i"],"usize")
    coefficient=f.cast("u64",f.call("load32ro","u32",v["c"],offset(f,f.const("usize",16),index,4)))
    mass=f.cast("u64",f.call("load32rw","u32",v["s"],offset(f,f.const("usize",16),v["i"],4)))
    score=f.calc("add",v["score"],f.calc("mul",coefficient,mass))
    f.jump("dot_loop",vals(v,row_names)+[f.calc("add",v["i"],f.const("usize",1),"usize"),score])
    v=f.block("row_done",row_fields+" score:u64")
    out=offset(f,offset(f,f.const("usize",16),v["d"],4),v["r"],8)
    f.call("store64","u32",v["s"],out,v["score"])
    next_row=f.calc("add",v["r"],f.const("usize",1),"usize")
    f.branch(f.cmp("gt",v["score"],v["best"]),"row_loop",vals(v,names)+[next_row,v["score"],f.cast("u32",v["r"])],
        "row_loop",vals(v,names)+[next_row,v["best"],v["winner"]])
    v=f.block("finish","s:mutbuf d:usize n:usize winner:u32")
    out=offset(f,offset(f,f.const("usize",16),v["d"],4),v["n"],8)
    f.call("store32","u32",v["s"],out,v["winner"])
    f.ret(f.const("u32",0))
    for code in (10,11,12):
        f.block("error"+str(code));f.ret(f.const("u32",code))
    return f.text()


def source():
    old=Path(__file__).parent.parent/"regime_belief_native_20261231/regime_q30.hepta"
    helpers=old.read_text().split("fn bayes_mass64",1)[0].split("\n",1)[1]
    return "hia-asm.v1 hepta.hia.program.v8 ndu_alpha_q30_v1\n"+helpers+store64()+kernel()


if __name__ == "__main__":
    path=Path(__file__).with_name("ndu_alpha_q30.hepta")
    text=source()
    if path.exists() and path.read_text()!=text:raise ValueError("different generated source already exists")
    path.write_text(text)
