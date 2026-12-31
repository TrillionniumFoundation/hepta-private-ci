"""HIA v9 source generator for exact four-mode posterior and the PST4 trigger."""
from premise import E, check, pinned, MASK, WIDTH, LIMBS, BITS

pinned(E/"joint_fact_memory/asm.py", "bd7ef0769b10360b08bcbe51ccd8c77050e18ea2671d9f5a2f2346780a51396f")
from asm import Emit

# Eight path integers followed by both weighted sides and trigger details.
OUT_WORDS = 10*LIMBS + 12


def program():
    q = Emit()
    q.lines = ["hia-asm.v2 hepta.hia.program.v9 pst4_exact\n"]
    add, sub, mul, shr = q.add, q.sub, q.mul, q.shr
    lt, eq, cond, AND, OR = q.lt, q.eq, q.sel, q.AND, q.OR
    read, write, call, n, line = q.load, q.write, q.call, q.n, q.line

    def jump(target, args):
        return target+"("+",".join(n(a) for a in args)+")"

    def block(name, arguments):
        def kind(a):
            if a.startswith("rd"):return "readbuf"
            if a.startswith("wr"):return "mutbuf"
            return "u64"
        line("block "+name+"("+",".join(s+":"+kind(s) for s in arguments)+")")

    def max2(a,b):
        return cond(lt(a,b),b,a)

    def distance(a,b):
        return sub(max2(a,b), cond(lt(a,b),a,b))

    def ge(a,b):
        return OR(lt(b,a),eq(a,b))

    def byte(word, i):
        return q.mask(shr(word,8*i),255)

    q.fn("number","bits:u64")
    exponent = shr("bits",23)
    mantissa = add(q.mask("bits",0x7fffff),1<<23)
    shift = sub(140,cond(eq("bits",0),127,exponent))
    q.ret(cond(eq("bits",0),0,shr(mantissa,shift)))
    q.end()

    # For each mode, advance both paths in place, processing low limbs first.
    q.fn("advance","w:readbuf,x:readbuf,d:mutbuf,m:u64,n:u64")
    offset = mul("m",2*WIDTH)
    coeff = []
    for obs in (0,1):
        for k in (0,1):
            packed = read("w",add(64*obs+8*k,mul("m",16)))
            coeff.extend([call("number",q.mask(packed,0xffffffff)),call("number",shr(packed,32))])
    write("d",offset,1)
    write("d",add(offset,WIDTH),1)
    base = ["x","d",offset,"n",*coeff]
    line("  jump "+jump("next",base+[0]))
    c = ["rdX","wrD","start","lenx"]+["v"+str(t) for t in range(5001,5009)]
    block("next", c+["epoch"])
    bit = eq(read("rdX",mul("epoch",8)),1)
    a = [cond(bit,c[8+j],c[4+j]) for j in range(4)]
    step = add("epoch",1)
    top = add(1,q.op("int.div.checked",step,5))
    line("  jump "+jump("limb",c+[step,top,*a,0,0,0]))
    base2 = ["rdY","wrE","at","total"] + ["v"+str(t) for t in range(5011,5019)]
    args = ["newtime","digits","aa","ab","ba","bb"]
    block("limb", base2+args+["j","ca","cb"])
    ptr = add("at",mul("j",8))
    other = add(ptr,WIDTH)
    left,right = read("wrE",ptr),read("wrE",other)
    u = add("ca",add(mul("aa",left),mul("ab",right)))
    v = add("cb",add(mul("ba",left),mul("bb",right)))
    write("wrE",ptr,q.mask(u,MASK))
    write("wrE",other,q.mask(v,MASK))
    j = add("j",1)
    repeat = jump("limb",base2+args+[j,shr(u,BITS),shr(v,BITS)])
    finish = jump("boundary",base2+["newtime",shr(u,BITS),shr(v,BITS)])
    line("  branch "+lt(j,"digits")+" "+repeat+" "+finish)
    more = ["rdZ","wrF","position","count"] + ["v"+str(t) for t in range(5021,5029)]
    block("boundary",more+["t","overa","overb"])
    # Expose any carry outside the proved active width as an arithmetic failure.
    ok = AND(eq("overa",0),eq("overb",0))
    line("  branch "+ok+" "+jump("carry",more+["t"])+" overflow()")
    again = ["rdO","wrG","initial","duration"] + ["v"+str(t) for t in range(5031,5039)]
    block("carry",again+["number_seen"])
    line("  branch "+lt("number_seen","duration")+" "+jump("next",again+["number_seen"])+" done()")
    block("done",[])
    q.ret(0)
    block("overflow",[])
    q.ret(1)
    q.end()

    # Multiply the static and all-state masses by their respective threshold weights.
    # The latest unequal limb wins, because traversal is least significant first.
    q.fn("posterior","out:mutbuf,lhs:u64,rhs:u64")
    line("  jump "+jump("column",["out","lhs","rhs",0,0,0,1]))
    block("column",["wrOut","a","b","k","oldl","oldr","geq"])
    pos = mul("k",8)
    values = [read("wrOut",add(pos,j*WIDTH)) for j in range(8)]
    static = add(values[0],values[1])
    total = static
    for word in values[2:]:
        total = add(total,word)
    l = add(mul("a",static),"oldl")
    r = add(mul("b",total),"oldr")
    lo,ro = q.mask(l,MASK),q.mask(r,MASK)
    write("wrOut",add(pos,8*WIDTH),lo)
    write("wrOut",add(pos,9*WIDTH),ro)
    greater = cond(eq(lo,ro),"geq",cond(lt(lo,ro),0,1))
    index = add("k",1)
    cont = jump("column",["wrOut","a","b",index,shr(l,BITS),shr(r,BITS),greater])
    stop = jump("finish",[greater,shr(l,BITS),shr(r,BITS)])
    line("  branch "+lt(index,LIMBS)+" "+cont+" "+stop)
    block("finish",["result","hi0","hi1"])
    q.ret(cond(AND(eq("hi0",0),eq("hi1",0)),"result",2))
    q.end()

    q.fn("trigger","weights:readbuf,stream:readbuf,trace:mutbuf,length:u64")
    p = read("weights",128)
    first,start,tail = byte(p,4),byte(p,5),byte(p,6)
    prefix_len = sub(max2("length",tail),tail)
    line("  jump "+jump("collect",["weights","stream","trace","length",first,start,prefix_len,0,0,0,0,0]))
    block("collect",["rdW","rdS","wrP","n","a","b","prefix","time","count","ca","cb","cp"])
    v = read("rdS",mul("time",8))
    hits = add("count",v)
    fa = add("ca",cond(lt("time","a"),v,0))
    fb = add("cb",cond(lt("time","b"),v,0))
    fp = add("cp",cond(lt("time","prefix"),v,0))
    step = add("time",1)
    scan = jump("collect",["rdW","rdS","wrP","n","a","b","prefix",step,hits,fa,fb,fp])
    final = jump("choice",["rdW","wrP","n","b","prefix",hits,fa,fb,fp])
    line("  branch "+lt(step,"n")+" "+scan+" "+final)
    block("choice",["rdQ","wrQ","size","start","pr","s","u","v","z"])
    t0 = read("rdQ",128)
    t1 = read("rdQ",134)
    first = byte(t0,4)
    tail,floor,scale,quota,k,r,limit,unit = [byte(t1,j) for j in range(8)]
    mass = call("posterior","wrQ",scale,quota)
    twice = mul(2,"s")
    positive,tie = lt("size",twice),eq("size",twice)
    evidence = distance(twice,"size")
    enough = AND(ge("size","start"),ge(evidence,floor))

    def aligned(x,n):
        twice_plus = mul(x,2)
        return cond(positive,cond(ge(twice_plus,n),1,0),cond(ge(n,twice_plus),1,0))

    n_first = cond(lt("size",first),"size",first)
    n_start = cond(lt("size","start"),"size","start")
    early = OR(tie,OR(eq(aligned("u",n_first),1),eq(aligned("v",n_start),1)))
    delta = distance(mul("z",2),"pr")
    tail_n = sub("size","pr")
    tail_hits = sub("s","z")
    matches = cond(positive,tail_hits,sub(tail_n,tail_hits))
    twice_agree = cond(tie,tail_n,mul(matches,2))
    # max(k*prefix-r*u,0), with u signed. Offset both sides by r*tail_n.
    left = add(mul(k,delta),mul(r,tail_n))
    right = mul(r,twice_agree)
    late_value = sub(max2(left,right),right)
    late = AND(ge("size",tail),ge(mul(mul(limit,limit),"pr"),mul(late_value,late_value)))
    ok = AND(AND(enough,eq(mass,1)),AND(early,late))
    vote = cond(ok,cond(positive,unit,add(unit,unit)),0)
    fields = [vote,mass,cond(enough,1,0),cond(early,1,0),cond(late,1,0),cond(positive,1,0),
              "s","u","v","z",twice_agree,late_value]
    for j,value in enumerate(fields):
        write("wrQ",10*WIDTH+j*8,value)
    q.ret(cond(lt(mass,2),0,1))
    q.end()

    q.fn("observe","w:readbuf,x:readbuf,d:mutbuf","u32")
    def length(buf):
        z = q.put("buffer.len("+buf+")","usize")
        return q.put('int.cast('+z+') {"mode":"checked"}')
    w,x,d = [length(name) for name in ("w","x","d")]
    valid = AND(AND(eq(w,142),eq(d,OUT_WORDS*8)),
                AND(AND(lt(0,x),lt(x,1025)),eq(q.mask(x,7),0)))
    line("  branch "+valid+" "+jump("work",["w","x","d",shr(x,3)])+" reject()")
    block("work",["rdA","rdB","wrC","steps"])
    line("  _ = buffer.fill(wrC,"+q.put("const 0","u8")+")")
    status = n(0)
    for model in range(4):
        status = add(status,call("advance","rdA","rdB","wrC",model,"steps"))
    status = add(status,call("trigger","rdA","rdB","wrC","steps"))
    line("  branch "+eq(status,0)+" done() reject()")
    block("done",[])
    q.ret(q.put("const 0","u32"))
    block("reject",[])
    q.ret(q.put("const 1","u32"))
    q.end()
    return "\n".join(q.lines)
