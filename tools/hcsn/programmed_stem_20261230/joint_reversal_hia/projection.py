"""A distinct projected HIA program. Only the arithmetic blocks are replaced."""
from kernel import Emit, program as exact, OUT_WORDS as EXACT_WORDS
from premise import check

OUT_WORDS = 40


def program(bits=52):
    check(bits in (20,24,52))
    Q = 1<<bits
    gate_bits = bits-22
    base = exact()
    prefix = base[:base.index("fn advance(")]
    suffix = base[base.index("fn trigger("):]
    # Keep the selection and input checks identical. Relocate the 12-word trace.
    for j in range(13):
        old = "const "+str((EXACT_WORDS-12+j)*8)+"\n"
        new = "const "+str((OUT_WORDS-12+j)*8)+"\n"
        check(suffix.count(old)==1)
        suffix = suffix.replace(old,new)
    q = Emit()
    q.i = 20000
    q.lines = [prefix]
    add, sub, mul, shr, eq, lt, sel = q.add, q.sub, q.mul, q.shr, q.eq, q.lt, q.sel
    read, write, line = q.load,q.write,q.line
    def high(a,b):return sel(lt(a,b),b,a)
    def low(a,b):return sel(lt(a,b),a,b)
    def jump(block,args):
        return block+"("+",".join(q.n(a) for a in args)+")"
    def norm(v):
        shift = q.n(7)
        for j in (8,9,10):
            shift = sel(lt(v,Q<<j),shift,j)
        return shift

    q.fn("advance","w:readbuf,x:readbuf,d:mutbuf,m:u64,n:u64")
    coeff = []
    for bit in (0,1):
        for j in (0,1):
            packed = read("w",add(64*bit+8*j,mul("m",16)))
            coeff.extend([q.call("number",q.mask(packed,0xffffffff)),q.call("number",shr(packed,32))])
    half = q.n(Q//2)
    line("  jump "+jump("step",["x","d","m","n"]+coeff+[0,half,half,0,0]))
    params = ["seq","out","mode","count"]+["k"+str(i) for i in range(8)]
    names = params+["t","a","b","p","s"]
    types = ["readbuf","mutbuf"]+["u64"]*(len(names)-2)
    line("block step("+",".join(k+":"+j for k,j in zip(names,types))+")")
    pos = eq(read("seq",mul("t",8)),1)
    f,g,h,l = [sel(pos,"k"+str(4+j),"k"+str(j)) for j in range(4)]
    x = add(mul(f,"a"),mul(g,"b"))
    y = add(mul(h,"a"),mul(l,"b"))
    mass = add(x,y)
    split = eq("mode",0)
    i = norm(sel(split,mul(2,x),mass))
    j = norm(sel(split,mul(2,y),mass))
    values = [shr(x,i),shr(y,j),add("p",i),add("s",j)]
    t = add("t",1)
    again = jump("step",params+[t]+values)
    done = jump("endmode",["out",mul("mode",32)]+values)
    line("  branch "+lt(t,"count")+" "+again+" "+done)
    line("block endmode(dest:mutbuf,at:u64,u:u64,v:u64,ei:u64,ej:u64)")
    for j,value in enumerate(["u","v","ei","ej"]):
        write("dest",add("at",8*j),value)
    q.ret(0)
    q.end()

    q.fn("posterior","out:mutbuf,lhs:u64,rhs:u64")
    state = [(read("out",32*k+8*j),read("out",32*k+8*j+16)) for k in range(4) for j in (0,1)]
    peak = q.n(0)
    for u,e in state:
        peak = high(peak,e)
    aligned = []
    for j,(u,e) in enumerate(state):
        v = shr(u,low(sub(peak,e),63))
        write("out",128+8*j,v)
        aligned.append(v)
    total = q.n(0)
    for v in aligned:
        total = add(total,v)
    a = mul("lhs",add(*aligned[:2]))
    b = mul("rhs",total)
    gap = sub(high(a,b),low(a,b))
    threshold = shr(total,gate_bits) if gate_bits>=0 else mul(total,1<<(-gate_bits))
    guard = sel(lt(threshold,gap),0,1)
    for i,v in enumerate([a,b,guard,total]):
        write("out",192+8*i,v)
    q.ret(sel(lt(a,b),0,1))
    q.end()
    q.lines.append(suffix)
    return "\n".join(q.lines)
