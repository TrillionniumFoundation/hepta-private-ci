"""Checked HIA v9 Q48 Markov update with 24-bit limbs and exact reward carry."""
from entry_runtime import E,pinned
pinned(E/"joint_fact_memory/asm.py", "bd7ef0769b10360b08bcbe51ccd8c77050e18ea2671d9f5a2f2346780a51396f")
from asm import Emit

Q,B = 2**48,2**24


def program():
    q = Emit()
    q.lines = ["hia-asm.v2 hepta.hia.program.v9 entry_transfer\n"]
    add,sub,mul,shr,mask = q.add,q.sub,q.mul,q.shr,q.mask
    eq,lt,AND,OR,sel = q.eq,q.lt,q.AND,q.OR,q.sel
    n,line,call = q.n,q.line,q.call

    def pos(i):
        return mul(i,8)

    def get(buf,i):
        return q.load(buf,pos(i))

    def put(buf,i,v):
        q.write(buf,pos(i),v)

    def jump(target,*args):
        return target+"("+",".join(n(a) for a in args)+")"

    def branch(test,good,bad="invalid()"):
        line("  branch "+test+" "+good+" "+bad)

    def length(b):
        return q.put('int.cast('+q.put("buffer.len("+b+")","usize")+') {"mode":"checked"}')

    # Validate the field, deterministic ages, state and carry before any write.
    q.fn("valid","w:readbuf,x:readbuf,m:u64,a:u64,b:u64,initial:u64")
    first_row = eq("initial",1)
    split = sel(first_row,1,get("x","m"))
    # Select indices before reading. Dynamic rows do not include a carry.
    carry = get("x",sel(first_row,0,add("m",1)))
    rest = get("x",sel(first_row,0,add("m",2)))
    rest = sel(first_row,0,rest)
    good = AND(lt(split,2),AND(lt(carry,48*Q+1),lt(rest,Q)))
    branch(good,jump("cell","w","x","m","a","b",split,0,0,0,0))
    line("block cell(w1:readbuf,x1:readbuf,m1:u64,a1:u64,b1:u64,s1:u64,i1:u64,j1:u64,p1:u64,z1:u64)")
    v = get("w1",add(mul("i1","m1"),"j1"))
    last = sub("m1",1)
    allowed = OR(lt("j1",add(add("a1","s1"),1)),eq("j1",last))
    dest = sel(eq("i1",last),last,sel(eq("i1",sub("m1",2)),"b1",add("i1",1)))
    expected = sel(eq("j1",dest),Q,0)
    gate = OR(AND(lt("i1","a1"),OR(allowed,eq(v,0))),
              AND(lt(sub("a1",1),"i1"),eq(v,expected)))
    valid = AND(lt(v,Q+1),gate)
    subtotal = add("p1",sel(valid,v,0))
    j = add("j1",1)
    branch(valid,jump("test","w1","x1","m1","a1","b1","s1","i1",j,subtotal,"z1"))
    line("block test(w2:readbuf,x2:readbuf,m2:u64,a2:u64,b2:u64,s2:u64,i2:u64,j2:u64,p2:u64,z2:u64)")
    branch(lt("j2","m2"),jump("cell","w2","x2","m2","a2","b2","s2","i2","j2","p2","z2"),
           jump("row","w2","x2","m2","a2","b2","s2","i2","p2","z2"))
    line("block row(w3:readbuf,x3:readbuf,m3:u64,a3:u64,b3:u64,s3:u64,i3:u64,p3:u64,z3:u64)")
    first = add(mul("i3","m3"),"a3")
    hit = add(get("w3",first),get("w3",add(first,1)))
    reward = get("w3",add(mul("m3","m3"),"i3"))
    x = get("x3","i3")
    good = AND(AND(eq("p3",Q),lt(x,Q+1)),eq(reward,sel(lt("i3","a3"),hit,0)))
    total = add("z3",sel(good,x,0))
    branch(good,jump("next","w3","x3","m3","a3","b3","s3",add("i3",1),total))
    line("block next(w4:readbuf,x4:readbuf,m4:u64,a4:u64,b4:u64,s4:u64,i4:u64,z4:u64)")
    branch(lt("i4","m4"),jump("cell","w4","x4","m4","a4","b4","s4","i4",0,0,"z4"),jump("sum","z4"))
    line("block sum(z5:u64)")
    q.ret(sel(eq("z5",Q),1,0))
    line("block invalid()")
    q.ret(0)
    q.end()

    # Column m denotes the appended reward vector. Store the remainder, return the quotient.
    q.fn("product","w:readbuf,x:readbuf,d:mutbuf,m:u64,j:u64")
    line("  jump "+jump("term","w","x","d","m","j",0,0,0,0))
    line("block term(w1:readbuf,x1:readbuf,d1:mutbuf,m1:u64,j1:u64,i1:u64,l1:u64,b1:u64,h1:u64)")
    location = sel(eq("j1","m1"),add(mul("m1","m1"),"i1"),add(mul("i1","m1"),"j1"))
    v = get("w1",location)
    u = get("x1","i1")
    al,ah = mask(v,B-1),shr(v,24)
    bl,bh = mask(u,B-1),shr(u,24)
    low = add("l1",mul(al,bl))
    cross = add("b1",add(mul(al,bh),mul(ah,bl)))
    high = add("h1",mul(ah,bh))
    i = add("i1",1)
    branch(lt(i,"m1"),jump("term","w1","x1","d1","m1","j1",i,low,cross,high),
           jump("finish","d1","m1","j1",low,cross,high))
    line("block finish(d2:mutbuf,m2:u64,j2:u64,l2:u64,b2:u64,h2:u64)")
    mid = add("b2",shr("l2",24))
    remainder = add(mask("l2",B-1),mul(mask(mid,B-1),B))
    dst = sel(eq("j2","m2"),add(mul("m2",4),2),add(mul("m2",2),"j2"))
    put("d2",dst,remainder)
    q.ret(add("h2",shr(mid,24)))
    q.end()

    # Descending remainder, then ascending column number.
    q.fn("position","d:mutbuf,m:u64,j:u64")
    target = add(mul(get("d",add(mul("m",2),"j")),128),sub("m","j"))
    line("  jump "+jump("scan","d","m",target,0,0))
    line("block scan(d1:mutbuf,m1:u64,k1:u64,i1:u64,r1:u64)")
    key = add(mul(get("d1",add(mul("m1",2),"i1")),128),sub("m1","i1"))
    rank = add("r1",sel(lt("k1",key),1,0))
    i = add("i1",1)
    branch(lt(i,"m1"),jump("scan","d1","m1","k1",i,rank),jump("done",rank))
    line("block done(r2:u64)")
    q.ret("r2")
    q.end()

    q.fn("enter","w:readbuf,x:readbuf,d:mutbuf","u32")
    sizes = AND(eq(length("w"),28320),AND(eq(length("x"),480),eq(length("d"),496)))
    branch(sizes,jump("shape","w","x","d"))
    line("block shape(w0:readbuf,x0:readbuf,d0:mutbuf)")
    branch(eq(call("valid","w0","x0",59,52,12,1),1),jump("ticket","x0","d0"))
    line("block ticket(x1:readbuf,d1:mutbuf)")
    ok = eq(get("x1",59),add(get("x1",52),get("x1",53)))
    for i in range(54,58):
        ok = AND(ok,eq(get("x1",i),0))
    branch(ok,jump("copy","x1","d1",0))
    line("block copy(x2:readbuf,d2:mutbuf,i2:u64)")
    put("d2","i2",get("x2","i2"))
    next_i = add("i2",1)
    branch(lt(next_i,59),jump("copy","x2","d2",next_i),jump("reward","x2","d2"))
    line("block reward(x3:readbuf,d3:mutbuf)")
    put("d3",59,1)
    put("d3",60,get("x3",59))
    put("d3",61,0)
    q.ret(q.put("const 0","u32"))
    line("block invalid()")
    q.ret(q.put("const 1","u32"))
    q.end()

    q.fn("advance","w:readbuf,x:readbuf,d:mutbuf","u32")
    m,a,b = 59,52,12
    dims = AND(eq(length("w"),28320),AND(eq(length("x"),496),eq(length("d"),1928)))
    branch(dims,jump("shape","w","x","d",m,a,b))
    line("block shape(w0:readbuf,x0:readbuf,d0:mutbuf,m0:u64,a0:u64,b0:u64)")
    branch(eq(call("valid","w0","x0","m0","a0","b0",0),1),jump("prod","w0","x0","d0","m0",0,Q))
    line("block prod(w1:readbuf,x1:readbuf,d1:mutbuf,m1:u64,j1:u64,k1:u64)")
    base = call("product","w1","x1","d1","m1","j1")
    put("d1",add("m1","j1"),base)
    left = sub("k1",base)
    j = add("j1",1)
    branch(lt(j,"m1"),jump("prod","w1","x1","d1","m1",j,left),
           jump("carry","w1","x1","d1","m1",left))
    line("block carry(w2:readbuf,x2:readbuf,d2:mutbuf,m2:u64,k2:u64)")
    at = mul("m2",4)
    put("d2",at,"k2")
    inc = call("product","w2","x2","d2","m2","m2")
    put("d2",add(at,1),inc)
    low = add(get("d2",add(at,2)),get("x2",add("m2",2)))
    high = add(add(get("x2",add("m2",1)),inc),shr(low,48))
    put("d2",add(at,3),high)
    put("d2",add(at,4),mask(low,Q-1))
    line("  jump "+jump("allocate","d2","m2","k2",0))
    line("block allocate(d3:mutbuf,m3:u64,k3:u64,j3:u64)")
    rank = call("position","d3","m3","j3")
    put("d3",add(mul("m3",3),"j3"),rank)
    put("d3","j3",add(get("d3",add("m3","j3")),sel(lt(rank,"k3"),1,0)))
    j = add("j3",1)
    branch(lt(j,"m3"),jump("allocate","d3","m3","k3",j),"done()")
    line("block done()")
    q.ret(q.put("const 0","u32"))
    line("block invalid()")
    q.ret(q.put("const 1","u32"))
    q.end()
    return "\n".join(q.lines)
