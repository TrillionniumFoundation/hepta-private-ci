"""Generate a HIA v9 Hamilton update, checked u64 throughout."""
from settings import E, pinned
pinned(E/"joint_fact_memory/asm.py", "bd7ef0769b10360b08bcbe51ccd8c77050e18ea2671d9f5a2f2346780a51396f")
from asm import Emit

OUT_WORDS = 82


def program():
    q = Emit()
    q.lines = ["hia-asm.v2 hepta.hia.program.v9 series_step\n"]
    add, sub, mul = q.add, q.sub, q.mul
    eq, lt, AND, select = q.eq, q.lt, q.AND, q.sel
    read, write, n, line = q.load, q.write, q.n, q.line

    def length(b):
        return q.put('int.cast('+q.put("buffer.len("+b+")","usize")+') {"mode":"checked"}')

    def divmod64(a, b):
        k = q.op("int.div.checked",a,b)
        return k, sub(a,mul(k,b))

    def jump(tag, *args):
        return tag+"("+",".join(n(a) for a in args)+")"

    def branch(test, t, f="reject()"):
        line("  branch "+test+" "+t+" "+f)

    q.fn("update","w:readbuf,l:readbuf,d:mutbuf","u32")
    size_ok = AND(eq(length("w"),128),AND(eq(length("l"),128),eq(length("d"),OUT_WORDS*8)))
    branch(size_ok,jump("scan","w","l","d",0,0,0))
    line("block scan(w0:readbuf,l0:readbuf,d0:mutbuf,o0:u64,s0:u64,a0:u64)")
    w, l = read("w0","o0"), read("l0","o0")
    ok = AND(lt(w,16777217),lt(l,16777217))
    branch(ok,jump("acc","w0","l0","d0","o0","s0","a0",w,l))
    line("block acc(w1:readbuf,l1:readbuf,d1:mutbuf,o1:u64,s1:u64,a1:u64,p1:u64,b1:u64)")
    s = add("s1","p1")
    a = add("a1",mul("p1","b1"))
    o = add("o1",8)
    branch(lt(o,128),jump("scan","w1","l1","d1",o,s,a),jump("verify","w1","l1","d1",s,a))
    line("block verify(w2:readbuf,l2:readbuf,d2:mutbuf,s2:u64,a2:u64)")
    branch(AND(eq("s2",16777216),lt(0,"a2")),jump("quot","w2","l2","d2","a2",0,16252928))
    line("block quot(w3:readbuf,l3:readbuf,d3:mutbuf,a3:u64,o3:u64,k3:u64)")
    v = mul(read("w3","o3"),read("l3","o3"))
    # (31*2^19)*v may exceed u64. Both split dividends are below 2^60.
    hi, r = divmod64(mul(v,3968),"a3")
    lo, r = divmod64(mul(r,4096),"a3")
    base = add(mul(hi,4096),lo)
    write("d3",add("o3",128),base)
    write("d3",add("o3",256),r)
    write("d3",add("o3",384),v)
    k = sub("k3",base)
    o = add("o3",8)
    branch(lt(o,128),jump("quot","w3","l3","d3","a3",o,k),jump("allocate","d3","a3",k))
    line("block allocate(d4:mutbuf,a4:u64,k4:u64)")
    write("d4",640,"a4")
    write("d4",648,"k4")
    line("  jump "+jump("rank","d4","k4",0,15))
    line("block rank(d5:mutbuf,k5:u64,o5:u64,j5:u64)")
    # Lexicographic descending remainder then ascending index.
    key = add(mul(read("d5",add("o5",256)),16),"j5")
    rank = n(0)
    for i in range(16):
        other = add(mul(read("d5",256+8*i),16),15-i)
        rank = add(rank,select(lt(key,other),1,0))
    write("d5",add("o5",512),rank)
    new = add(read("d5",add("o5",128)),select(lt(rank,"k5"),32769,32768))
    write("d5","o5",new)
    # HIA evaluates operands eagerly. Avoid 0-1 on the terminal iteration.
    j = sub("j5",select(eq("j5",0),0,1))
    o = add("o5",8)
    branch(lt(o,128),jump("rank","d5","k5",o,j),"done()")
    line("block done()")
    q.ret(q.put("const 0","u32"))
    line("block reject()")
    q.ret(q.put("const 1","u32"))
    q.end()
    return "\n".join(q.lines)
