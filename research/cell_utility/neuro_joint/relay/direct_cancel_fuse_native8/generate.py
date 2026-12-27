"""Build an unrolled HIA program using only unsigned checked divisors."""
from pathlib import Path


Q = 1<<18


def source(fused=False):
    lines = ["hia-asm.v1 hepta.hia.program.v8 hepta_fuse8_v1",
             "fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)",
             "block entry(input:readbuf,output:mutbuf,scratch:mutbuf)"]
    emit = lines.append
    def op(code,*args,kind="u64",attr=""):
        key = "r"+str(len(lines))
        emit(f"  {key}:{kind} = {code}("+",".join(args)+")"+attr)
        return key
    def const(v,kind="u64"):
        return op("const",kind=kind,attr=' {"value":'+str(v)+'}')
    def call(f,*x,kind="u64"):
        return op("call",*x,kind=kind,attr=' {"function":"'+f+'"}')
    def combine(code,args,kind="u64"):
        a,*others = list(args)
        for b in others:
            a = op(code,a,b,kind=kind)
        return a
    def mul(a,b):
        return op("int.mul.wrap",a,b)
    def total(*x):
        return combine("int.add.wrap",x)
    def minus(a,b):
        return op("int.sub.wrap",a,b)
    def divide(a,b):
        return op("int.div.checked",a,b)
    def cmp(c,a,b):
        return op("compare."+c,a,b,kind="bool")
    def join(*xs):
        return ",".join(xs)
    def declare(names):
        return join(*(s+":u64" for s in names))
    size,room = [op("buffer.len",v,kind="usize") for v in ("input","output")]
    valid = op("bool.and",cmp("eq",size,const(24,"usize")),cmp("ge",room,const(56,"usize")),kind="bool")
    emit(f"  branch {valid} read(input,output) short()")
    emit("block read(i:readbuf,o:mutbuf)")
    width = const(4,"usize")
    fields = [call("hr_read","i",const(k*4,"usize"),width) for k in range(6)]
    a,t,c,m,d,s = fields
    okmass = total(call("above",a,const(5)),call("above",const(5),a))
    checks = [cmp("ge",a,const(4)),cmp("le",a,const(7)),cmp("eq",okmass,const(1)),
              cmp("le",t,const(8)),cmp("le",m,const(56)),cmp("le",c,t),cmp("le",d,m),
              cmp("ge",s,const(1)),cmp("le",s,const(2))]
    valid = combine("bool.and",checks,kind="bool")
    emit(f"  branch {valid} state(o,{join(*fields)}) invalid()")
    names = [f"f{k}" for k in range(6)]
    emit(f"block state(out:mutbuf,{declare(names)})")
    a,t,c,m,d,s = names
    one,two,eight = const(1),const(2),const(8)
    unit = const(Q)
    T = total(eight,t)
    x = total(a,c)
    B = total(T,m)
    full = divide(m,eight)
    rem = minus(m,mul(eight,full))
    u = total(mul(const(64),full),mul(rem,rem))
    K = total(mul(const(16),m),mul(m,m),u,call("above",one,m))
    am = mul(eight,m)
    P = mul(am,B)
    D = mul(T,K)
    if fused:
        num = total(mul(minus(D,mul(am,m)),x),mul(mul(am,T),d))
        den = mul(D,T)
    else:
        num = total(mul(mul(minus(D,P),B),x),mul(mul(P,T),total(x,d)))
        den = mul(mul(D,T),B)
    first = divide(total(mul(const(2*Q),num),den),mul(two,den))
    other = minus(unit,first)
    outputs = [first,mul(minus(two,s),other),mul(minus(s,one),other),P,D,T,u]
    for i,v in enumerate(outputs):
        call("hr_write","out",const(i*8,"usize"),v,kind="u32")
    for code,block in ((0,None),(100,"invalid"),(102,"short")):
        if block:
            emit(f"block {block}()")
        emit("  ret("+const(code,"u32")+")")
    emit("end")
    emit("""
fn above(a:u64,b:u64) -> (u64) effects(trap) entry(entry)
block entry(a:u64,b:u64)
  check:bool = compare.gt(a,b)
  branch check yes() no()
block yes()
  one:u64 = const() {"value":1}
  ret(one)
block no()
  zero:u64 = const() {"value":0}
  ret(zero)
end
""")
    template = Path(__file__).resolve().parent.parent/"direct_cancel_delta/request.hepta"
    emit("fn hr_read("+template.read_text().split("fn hr_read(",1)[1])
    return ("\n".join(lines).rstrip()+"\n").encode()


if __name__=="__main__":
    import sys
    print(source("fused" in sys.argv).decode(),end="")
