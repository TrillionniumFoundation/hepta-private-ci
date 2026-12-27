"""Build an unrolled HIA program using only unsigned checked divisors."""
from pathlib import Path


Q = 1<<18


def source(gradient=False):
    lines = ["hia-asm.v1 hepta.hia.program.v8 hepta_shift8_v1",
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
    valid = op("bool.and",cmp("eq",size,const(32,"usize")),cmp("ge",room,const(56,"usize")),kind="bool")
    emit(f"  branch {valid} read(input,output) short()")
    emit("block read(i:readbuf,o:mutbuf)")
    width = const(4,"usize")
    fields = [call("hr_read","i",const(k*4,"usize"),width) for k in range(8)]
    a,b,n,d = fields[:3],fields[3],fields[4],fields[5:]
    checks = [cmp("ge",v,const(1)) for v in a]
    checks += [cmp("eq",total(*a),b),cmp("ge",n,const(3)),cmp("le",n,const(3323)),
               cmp("le",total(*d),const(5552))]
    valid = combine("bool.and",checks,kind="bool")
    emit(f"  branch {valid} state(o,{join(*fields)}) invalid()")
    names = [f"f{k}" for k in range(8)]
    emit(f"block state(w:mutbuf,{declare(names)})")
    a,b,n,d = names[:3],names[3],names[4],names[5:]
    m = total(*d)
    next_b = total(b,mul(n,m))
    checks = [cmp("eq",mul(divide(b,n),n),b),
              cmp("le",next_b,mul(n,total(n,const(5552))))]
    valid = combine("bool.and",checks,kind="bool")
    emit(f"  branch {valid} compute(w,{join(*names,m,next_b)}) invalid()")
    names = [f"z{k}" for k in range(10)]
    emit(f"block compute(out:mutbuf,{declare(names)})")
    a,weight,n,d = names[:3],names[3],names[4],names[5:8]
    m,next_b = names[8:]
    unit,four = const(Q),const(4)
    cells = [mul(v,unit) for v in a]
    pred = [divide(v,weight) for v in cells]
    ranks = [total(mul(four,minus(v,mul(z,weight))),const(2-j))
             for j,(v,z) in enumerate(zip(cells,pred,strict=True))]
    missing = minus(unit,total(*pred))
    estimates = []
    for j,z in enumerate(pred):
        others = [ranks[k] for k in range(3) if k!=j]
        wins = total(*(call("above",a,ranks[j]) for a in others))
        estimates.append(total(z,call("above",missing,wins)))
    if gradient:
        updated = [divide(minus(total(mul(v,next_b),mul(mul(n,t),weight)),
                                mul(mul(n,m),v)),weight) for v,t in zip(a,d,strict=True)]
    else:
        updated = [total(v,mul(n,t)) for v,t in zip(a,d,strict=True)]
    outputs = estimates+updated+[next_b]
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
    print(source("gradient" in sys.argv).decode(),end="")
