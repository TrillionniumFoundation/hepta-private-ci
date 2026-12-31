"""Generate checked HIA for unnormalized Q16 Bayesian integer mass."""
from pathlib import Path
from ..numeric_belief_native_20261231.build_bayes_q30 import Function,vals


def offset(f,base,index,width):
    return f.calc("add",base,f.calc("mul",index,f.const("usize",width),"usize"),"usize")


def kernel():
    f=Function("exact_bank_step","c:readbuf s:mutbuf o:u32","u32","read,write,trap")
    v=f.args
    cn=f.op("usize","buffer.len",v["c"]);sn=f.op("usize","buffer.len",v["s"])
    valid=f.all(f.cmp("ge",cn,f.const("usize",12)),f.cmp("ge",sn,f.const("usize",16)),f.cmp("le",v["o"],f.const("u32",1)))
    f.branch(valid,"header",vals(v,"c s o")+[cn,sn],"error10")
    v=f.block("header","c:readbuf s:mutbuf o:u32 cn:usize sn:usize")
    def load(kind,position):
        return f.call("load32ro" if kind=="c" else "load32rw","u32",v[kind],f.const("usize",position))
    cm,k,l=load("c",0),load("c",4),load("c",8)
    sm,sk,sl,t=[load("s",p) for p in (0,4,8,12)]
    valid=f.all(f.cmp("eq",cm,f.const("u32",int.from_bytes(b"EIC1","little"))),
        f.cmp("eq",sm,f.const("u32",int.from_bytes(b"EIS1","little"))),f.cmp("eq",k,sk),f.cmp("eq",l,sl),
        f.cmp("ge",k,f.const("u32",1)),f.cmp("le",k,f.const("u32",64)),
        f.cmp("ge",l,f.const("u32",2)),f.cmp("le",l,f.const("u32",1023)))
    f.branch(valid,"extent",vals(v,"c s")+[f.cast("usize",k),f.cast("usize",l),t]+vals(v,"o cn sn"),"error10")
    common="c:readbuf s:mutbuf k:usize l:usize t:u32 o:u32";names="c s k l t o"
    v=f.block("extent",common+" cn:usize sn:usize")
    ec=offset(f,f.const("usize",12),v["k"],8)
    es=offset(f,f.const("usize",16),f.calc("mul",v["k"],v["l"],"usize"),16)
    f.branch(f.all(f.cmp("eq",v["cn"],ec),f.cmp("eq",v["sn"],es)),"clock",vals(v,names),"error10")
    v=f.block("clock",common)
    f.branch(f.cmp("lt",v["t"],f.const("u32",0xffffffff)),"parameter_loop",vals(v,names)+[f.const("usize",0)],"error14")
    v=f.block("parameter_loop",common+" i:usize")
    f.branch(f.cmp("lt",v["i"],v["k"]),"parameter_item",vals(v,names+" i"),"component_loop",vals(v,names)+[f.const("usize",0)])
    v=f.block("parameter_item",common+" i:usize")
    p=f.call("load32ro","u32",v["c"],offset(f,f.const("usize",12),v["i"],8))
    h=f.call("load32ro","u32",v["c"],offset(f,f.const("usize",16),v["i"],8))
    valid=f.all(f.cmp("gt",p,f.const("u32",0)),f.cmp("lt",p,f.const("u32",65536)),f.cmp("le",h,f.const("u32",32768)))
    f.branch(valid,"parameter_loop",vals(v,names)+[f.calc("add",v["i"],f.const("usize",1),"usize")],"error11")
    component_fields=common+" j:usize"
    v=f.block("component_loop",component_fields)
    dimension=f.calc("mul",v["k"],f.const("usize",2),"usize")
    f.branch(f.cmp("lt",v["j"],dimension),"component_top",vals(v,names+" j"),"pair_loop",vals(v,names)+[f.const("usize",0)])
    v=f.block("component_top",component_fields)
    last=f.calc("sub",f.calc("mul",f.calc("add",v["j"],f.const("usize",1),"usize"),v["l"],"usize"),f.const("usize",1),"usize")
    top=f.call("load32rw","u32",v["s"],offset(f,f.const("usize",16),last,4))
    f.branch(f.cmp("eq",top,f.const("u32",0)),"positive_loop",vals(v,names+" j")+[f.const("usize",0),f.const("u32",0)],"error13")
    positive_fields=component_fields+" i:usize seen:u32"
    v=f.block("positive_loop",positive_fields)
    f.branch(f.cmp("lt",v["i"],v["l"]),"positive_item",vals(v,names+" j i seen"),"positive_check",vals(v,names+" j seen"))
    v=f.block("positive_item",positive_fields)
    index=f.calc("add",f.calc("mul",v["j"],v["l"],"usize"),v["i"],"usize")
    word=f.call("load32rw","u32",v["s"],offset(f,f.const("usize",16),index,4))
    seen=f.op("u32","bit.or",v["seen"],word)
    f.jump("positive_loop",vals(v,names+" j")+[f.calc("add",v["i"],f.const("usize",1),"usize"),seen])
    v=f.block("positive_check",component_fields+" seen:u32")
    f.branch(f.cmp("gt",v["seen"],f.const("u32",0)),"component_loop",vals(v,names)+[f.calc("add",v["j"],f.const("usize",1),"usize")],"error12")
    pair_fields=common+" j:usize";pair_names=names+" j"
    v=f.block("pair_loop",pair_fields)
    f.branch(f.cmp("lt",v["j"],v["k"]),"pair_setup",vals(v,pair_names),"copy_loop",vals(v,"s k l t")+[f.const("usize",0)])
    v=f.block("pair_setup",pair_fields)
    p=f.cast("u64",f.call("load32ro","u32",v["c"],offset(f,f.const("usize",12),v["j"],8)))
    h=f.cast("u64",f.call("load32ro","u32",v["c"],offset(f,f.const("usize",16),v["j"],8)))
    observed=f.cast("u64",v["o"]);other=f.calc("sub",f.const("u64",1),observed)
    ep=f.calc("add",f.calc("mul",observed,p),f.calc("mul",other,f.calc("sub",f.const("u64",65536),p)))
    en=f.calc("sub",f.const("u64",65536),ep)
    f.branch(f.cmp("eq",v["t"],f.const("u32",0)),"first_coefficients",vals(v,pair_names)+[ep,en],"later_coefficients",vals(v,pair_names)+[ep,en,h])
    coefficients=" aa:u64 ab:u64 ba:u64 bb:u64";coef_names=" aa ab ba bb"
    v=f.block("first_coefficients",pair_fields+" ep:u64 en:u64")
    f.jump("limb_loop",vals(v,pair_names)+[v["ep"],f.const("u64",0),f.const("u64",0),v["en"],f.const("usize",0),f.const("u64",0),f.const("u64",0)])
    v=f.block("later_coefficients",pair_fields+" ep:u64 en:u64 h:u64")
    same=f.calc("sub",f.const("u64",65536),v["h"])
    coeffs=[f.calc("mul",v["ep"],same),f.calc("mul",v["ep"],v["h"]),f.calc("mul",v["en"],v["h"]),f.calc("mul",v["en"],same)]
    f.jump("limb_loop",vals(v,pair_names)+coeffs+[f.const("usize",0),f.const("u64",0),f.const("u64",0)])
    limb_fields=pair_fields+coefficients+" i:usize carrya:u64 carryb:u64";limb_names=pair_names+coef_names+" i carrya carryb"
    v=f.block("limb_loop",limb_fields)
    f.branch(f.cmp("lt",v["i"],v["l"]),"limb_item",vals(v,limb_names),"pair_loop",vals(v,names)+[f.calc("add",v["j"],f.const("usize",1),"usize")])
    v=f.block("limb_item",limb_fields)
    index=f.calc("add",f.calc("mul",f.calc("mul",v["j"],f.const("usize",2),"usize"),v["l"],"usize"),v["i"],"usize")
    ap=offset(f,f.const("usize",16),index,4);bp=offset(f,ap,v["l"],4)
    a=f.cast("u64",f.call("load32rw","u32",v["s"],ap));b=f.cast("u64",f.call("load32rw","u32",v["s"],bp))
    ya=f.calc("add",f.calc("add",f.calc("mul",a,v["aa"]),f.calc("mul",b,v["ab"])),v["carrya"])
    yb=f.calc("add",f.calc("add",f.calc("mul",a,v["ba"]),f.calc("mul",b,v["bb"])),v["carryb"])
    size=f.calc("mul",v["k"],v["l"],"usize")
    f.call("store32","u32",v["s"],offset(f,ap,size,8),f.cast("u32",ya))
    f.call("store32","u32",v["s"],offset(f,bp,size,8),f.cast("u32",yb))
    f.jump("limb_loop",vals(v,pair_names+coef_names)+[f.calc("add",v["i"],f.const("usize",1),"usize"),f.calc("shr",ya,f.const("u64",32)),f.calc("shr",yb,f.const("u64",32))])
    copy_fields="s:mutbuf k:usize l:usize t:u32 i:usize"
    v=f.block("copy_loop",copy_fields)
    count=f.calc("mul",f.calc("mul",v["k"],v["l"],"usize"),f.const("usize",2),"usize")
    f.branch(f.cmp("lt",v["i"],count),"copy_item",vals(v,"s k l t i"),"finish",vals(v,"s t"))
    v=f.block("copy_item",copy_fields)
    size=f.calc("mul",v["k"],v["l"],"usize");to=offset(f,f.const("usize",16),v["i"],4)
    word=f.call("load32rw","u32",v["s"],offset(f,to,size,8))
    f.call("store32","u32",v["s"],to,word)
    f.jump("copy_loop",vals(v,"s k l t")+[f.calc("add",v["i"],f.const("usize",1),"usize")])
    v=f.block("finish","s:mutbuf t:u32")
    f.call("store32","u32",v["s"],f.const("usize",12),f.calc("add",v["t"],f.const("u32",1),"u32"))
    f.ret(f.const("u32",0))
    for code in (10,11,12,13,14):
        f.block("error"+str(code));f.ret(f.const("u32",code))
    return f.text()


def source():
    old=Path(__file__).parent.parent/"regime_belief_native_20261231/regime_q30.hepta"
    helpers=old.read_text().split("fn bayes_mass64",1)[0].split("\n",1)[1]
    return "hia-asm.v1 hepta.hia.program.v8 exact_bank_step_v1\n"+helpers+kernel()


if __name__=="__main__":
    path=Path(__file__).with_name("exact_bank_step.hepta");text=source()
    if path.exists() and path.read_text()!=text:raise ValueError("different generated source already exists")
    path.write_text(text)
