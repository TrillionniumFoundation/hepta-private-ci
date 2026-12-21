"""Generate two bounded HIA entries using the exact existing HIA emitters/helpers."""
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BUFFERS=["readbuf","mutbuf","mutbuf"]
S,Q,P=1<<24,1<<16,1<<12
PINS={
    "generic_generator.py":"1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189",
    "forward_generator.py":"c4ecd23309d2fc03d1f6124be5fb54033b1b02713c3f26a798faa877bb353ad5",
    "vjp_generator.py":"e540dad4274b5f4ce5090c56a5b53cf2ef1a31970ccf3d776d27c71252dc9627",
    "temporal_be_q24.hepta":"a9e74e318b19f5c6c8ee0367184856069dc51935781194e6713c212ac009eba2",
    "temporal_be_vjp_q16.hepta":"1a29e8def9587c520135f1d0cc134f1fb3589032606720d1331bedb45acc7577",
}
def pinned(name):
    path=ROOT/"pinned"/name;raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINS[name]:
        raise ValueError("pinned dependency changed: "+name)
    namespace={"__name__":"pinned_hia_emitter","__file__":str(path)}
    exec(compile(raw,str(path),"exec"),namespace)
    return namespace

def signed(f,op,*values):
    return f.op("i64",f"{op}({','.join(values)})")
def constant(f,value):
    return f.cast(f.const(value),"i64")
def call(f,name,*values):
    return f.op("i64",f'call({",".join(values)}) {{"function":"{name}"}}')
def norm2(f,x,y):
    return signed(f,"int.add.checked",signed(f,"int.mul.checked",x,x),signed(f,"int.mul.checked",y,y))
def store64(f,output,index,value):
    raw=f.cast(value)
    f.call("f6",output,f.const(index),raw)
    f.call("f6",output,f.const(index+1),f.calc("int.shr.checked",raw,f.const(32)))

def loss_entry(Function):
    f=Function("f0",BUFFERS,"u32")
    source,output,workspace=f.args
    valid=f.both(*[f.compare("eq",f.cast(f.op("usize",f"buffer.len({b})")),f.const(n))
                   for b,n in zip(f.args,(16,16,0))])
    f.branch(valid,"b1",f.args,"b99",f.args)
    source,output,workspace=f.block("b1",BUFFERS)
    values=[call(f,"f1",source,f.const(i)) for i in range(4)]
    buffers=[source,output,workspace]
    valid=f.both(*[f.compare("le",f.call("f3",v),f.const(S//4)) for v in values])
    f.branch(valid,"b2",buffers+values,"b99",buffers)
    source,output,workspace,zx,zy,yx,yy=f.block("b2",BUFFERS+["i64"]*4)
    buffers=[source,output,workspace];values=[zx,zy,yx,yy]
    valid=f.both(f.compare("le",norm2(f,zx,zy),constant(f,(S//4)**2)),
                 f.compare("le",norm2(f,yx,yy),constant(f,(S//4)**2)))
    f.branch(valid,"b3",buffers+values,"b99",buffers)
    source,output,workspace,zx,zy,yx,yy=f.block("b3",BUFFERS+["i64"]*4)
    ex=signed(f,"int.sub.checked",zx,yx);ey=signed(f,"int.sub.checked",zy,yy)
    ax=call(f,"f5",ex,constant(f,256));ay=call(f,"f5",ey,constant(f,256))
    loss=norm2(f,ex,ey)
    f.call("f6",output,f.const(0),f.cast(ax));f.call("f6",output,f.const(1),f.cast(ay))
    store64(f,output,2,loss)
    f.ret(f.cast(f.const(16),"u32"))
    f.block("b99",BUFFERS);f.ret(f.cast(f.const(0xffffffff),"u32"))
    return f.finish()

def update_entry(Function):
    f=Function("f0",BUFFERS,"u32")
    source,output,workspace=f.args
    valid=f.both(f.compare("eq",f.cast(f.op("usize",f"buffer.len({workspace})")),f.const(8)),
                 f.compare("eq",f.cast(f.op("usize",f"buffer.len({output})")),f.const(24)))
    f.branch(valid,"b1",f.args,"b99",f.args)
    source,output,workspace=f.block("b1",BUFFERS)
    m,reserved=[f.call("f2",workspace,f.const(i)) for i in range(2)]
    ux,uy=[f.cast(f.cast(f.call("f2",workspace,f.const(i)),"i16"),"i64") for i in (2,3)]
    buffers=[source,output,workspace]
    valid=f.both(f.compare("ge",m,f.const(1)),f.compare("le",m,f.const(16)),
        f.compare("eq",reserved,f.const(0)),
        *[f.compare("le",f.call("f3",u),f.const(P//4)) for u in (ux,uy)])
    f.branch(valid,"b2",buffers+[m,ux,uy],"b99",buffers)
    source,output,workspace,m,ux,uy=f.block("b2",BUFFERS+["u64","i64","i64"])
    buffers=[source,output,workspace]
    valid=f.both(f.compare("eq",f.cast(f.op("usize",f"buffer.len({source})")),f.calc("int.mul.checked",m,f.const(24))),
        f.compare("le",norm2(f,ux,uy),constant(f,(P//4)**2)))
    zero=constant(f,0)
    f.branch(valid,"b3",buffers+[m,f.const(0),ux,uy,zero,zero],"b99",buffers)
    loop=BUFFERS+["u64","u64"]+["i64"]*4
    source,output,workspace,m,index,ux,uy,gx,gy=f.block("b3",loop)
    buffers=[source,output,workspace]
    f.branch(f.compare("ge",index,m),"b6",buffers+[ux,uy,gx,gy],"b4",buffers+[m,index,ux,uy,gx,gy])
    source,output,workspace,m,index,ux,uy,gx,gy=f.block("b4",loop)
    offset=f.calc("int.mul.checked",index,f.const(6))
    px,py=[call(f,"f1",source,f.calc("int.add.checked",offset,f.const(i))) for i in (4,5)]
    buffers=[source,output,workspace];args=buffers+[m,index,ux,uy,gx,gy]
    valid=f.both(*[f.compare("le",f.call("f3",v),f.const(Q)) for v in (px,py)])
    f.branch(valid,"b41",args+[px,py],"b99",buffers)
    source,output,workspace,m,index,ux,uy,gx,gy,px,py=f.block("b41",loop+["i64"]*2)
    buffers=[source,output,workspace]
    valid=f.compare("le",norm2(f,px,py),constant(f,Q*Q))
    next_index=f.calc("int.add.checked",index,f.const(1))
    nx=signed(f,"int.add.checked",gx,px);ny=signed(f,"int.add.checked",gy,py)
    f.branch(valid,"b3",buffers+[m,next_index,ux,uy,nx,ny],"b99",buffers)
    source,output,workspace,ux,uy,gx,gy=f.block("b6",BUFFERS+["i64"]*4)
    next_values=[call(f,"f5",signed(f,"int.sub.checked",signed(f,"int.mul.checked",constant(f,32),u),g),constant(f,32))
                 for u,g in ((ux,gx),(uy,gy))]
    buffers=[source,output,workspace]
    valid=f.both(*[f.compare("le",f.call("f3",v),f.const(P//4)) for v in next_values])
    f.branch(valid,"b7",buffers+next_values+[gx,gy],"b98",buffers)
    source,output,workspace,ux,uy,gx,gy=f.block("b7",BUFFERS+["i64"]*4)
    buffers=[source,output,workspace]
    valid=f.compare("le",norm2(f,ux,uy),constant(f,(P//4)**2))
    f.branch(valid,"b8",buffers+[ux,uy,gx,gy],"b98",buffers)
    source,output,workspace,ux,uy,gx,gy=f.block("b8",BUFFERS+["i64"]*4)
    raw_x=f.calc("bit.and",f.cast(ux),f.const(65535))
    raw_y=f.calc("int.shl.checked",f.calc("bit.and",f.cast(uy),f.const(65535)),f.const(16))
    f.call("f6",output,f.const(0),f.calc("bit.or",raw_x,raw_y))
    f.call("f6",output,f.const(1),f.const(0))
    store64(f,output,2,gx);store64(f,output,4,gy)
    f.ret(f.cast(f.const(24),"u32"))
    f.block("b98",BUFFERS);f.ret(f.cast(f.const(0xfffffffe),"u32"))
    f.block("b99",BUFFERS);f.ret(f.cast(f.const(0xffffffff),"u32"))
    return f.finish()

def render(name):
    generic=pinned("generic_generator.py");forward=pinned("forward_generator.py");vjp=pinned("vjp_generator.py")
    Function=generic["Function"]
    entry={"terminal_loss_adjoint_q16":loss_entry,"shared_drive_update_q12":update_entry}[name]
    functions=[entry(Function),forward["read_long"](Function),generic["read_short"]("f2","mutbuf"),
        forward["absolute"](Function),vjp["round_ratio"](Function),forward["store_long"](Function)]
    return f"hia-asm.v1 hepta.hia.program.v9 {name}\n"+"\n".join(functions)+"\n"
