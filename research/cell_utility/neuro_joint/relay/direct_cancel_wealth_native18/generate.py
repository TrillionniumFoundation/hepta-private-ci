"""Build an unrolled HIA program using only unsigned checked divisors."""
from pathlib import Path


Q,W = 1<<18,1<<24


def source():
    lines = ["hia-asm.v1 hepta.hia.program.v8 hepta_wealth18_v1",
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
    valid = op("bool.and",cmp("eq",size,const(72,"usize")),cmp("ge",room,const(56,"usize")),kind="bool")
    emit(f"  branch {valid} read(input,output) short()")
    emit("block read(i:readbuf,o:mutbuf)")
    width = const(4,"usize")
    fields = [call("hr_read","i",const(k*4,"usize"),width) for k in range(18)]
    w,q,y,d = fields[:4],fields[4:16],fields[16],fields[17]
    one,unit,weight = const(1),const(Q),const(W)
    checks = [cmp("ge",m,one) for m in w]
    checks += [cmp("eq",total(*w),weight)]
    checks += [cmp("eq",total(*q[j:j+3]),unit) for j in range(0,12,3)]
    checks += [cmp("le",y,const(3)),op("bool.or",cmp("eq",d,const(2)),cmp("eq",d,const(4)),kind="bool")]
    valid = combine("bool.and",checks,kind="bool")
    # Bound branch argument lists to 16 and reload omitted words from the immutable input.
    keep = 14
    emit(f"  branch {valid} forecast(i,o,{join(*fields[:keep])}) invalid()")
    names = [f"x{k}" for k in range(18)]
    emit(f"block forecast(fi:readbuf,fo:mutbuf,{declare(names[:keep])})")
    width = const(4,"usize")
    names[keep:] = [call("hr_read","fi",const(k*4,"usize"),width) for k in range(keep,18)]
    w,q,y,d = names[:4],names[4:16],names[16],names[17]
    one,unit,weight,four = const(1),const(Q),const(W),const(4)
    cells = [total(*(mul(m,q[3*i+j]) for i,m in enumerate(w))) for j in range(3)]
    pred = [divide(v,weight) for v in cells]
    ranks = [total(mul(four,minus(v,mul(z,weight))),const(2-j))
             for j,(v,z) in enumerate(zip(cells,pred,strict=True))]
    missing = minus(unit,total(*pred))
    estimates = []
    for j,z in enumerate(pred):
        others = [ranks[k] for k in range(3) if k!=j]
        wins = total(*(call("above",a,ranks[j]) for a in others))
        estimates.append(total(z,call("above",missing,wins)))
    waiting = cmp("eq",y,const(3))
    emit(f"  branch {waiting} save(fo,{join(*estimates,*w)}) paid(fi,fo,{join(*estimates,*names[:keep-3])})")
    names = [f"z{k}" for k in range(18)]
    p = ["p0","p1","p2"]
    emit(f"block paid(pi:readbuf,po:mutbuf,{declare(p+names[:keep-3])})")
    width = const(4,"usize")
    names[keep-3:] = [call("hr_read","pi",const(k*4,"usize"),width) for k in range(keep-3,18)]
    w,q,y,d = names[:4],names[4:16],names[16],names[17]
    unit,one,four = const(Q),const(1),const(4)
    den = mul(d,const(Q*Q))
    base = minus(total(den,*(mul(x,x) for x in p)),total(mul(unit,call("at",y,*p)),const(5*Q)))
    b = []
    for i,m in enumerate(w):
        qi = q[3*i:3*i+3]
        pos = total(base,mul(unit,call("at",y,*qi)))
        sub = total(*(mul(x,z) for x,z in zip(p,qi,strict=True)))
        num = mul(m,minus(pos,sub))
        b.append(divide(total(num,minus(den,one)),den))
    free = minus(const(W),total(*b))
    share = divide(free,four)
    left = minus(free,mul(share,four))
    updated = [total(v,share,call("above",left,const(i))) for i,v in enumerate(b)]
    emit(f"  jump save(po,{join(*p,*updated)})")
    outputs = [f"s{j}" for j in range(7)]
    emit(f"block save(out:mutbuf,{declare(outputs)})")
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

fn at(y:u64,a:u64,b:u64,c:u64) -> (u64) effects(trap) entry(entry)
block entry(y:u64,a:u64,b:u64,c:u64)
  z:u64 = const() {"value":0}
  first:bool = compare.eq(y,z)
  branch first take(a) second(y,b,c)
block second(t:u64,u:u64,v:u64)
  unit:u64 = const() {"value":1}
  middle:bool = compare.eq(t,unit)
  branch middle take(u) take(v)
block take(x:u64)
  ret(x)
end
""")
    template = Path(__file__).resolve().parent.parent/"direct_cancel_delta/request.hepta"
    emit("fn hr_read("+template.read_text().split("fn hr_read(",1)[1])
    return ("\n".join(lines).rstrip()+"\n").encode()


if __name__=="__main__":
    print(source().decode(),end="")
