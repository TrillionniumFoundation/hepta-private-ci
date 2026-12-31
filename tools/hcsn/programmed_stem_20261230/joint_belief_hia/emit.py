"""HIA v9. Integer paths with independent exponents for the unmixed hidden states."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from binding import *
from asm import Emit

def program(modes=TYPES):
    need(tuple(modes) in (TYPES,(28,),(10,)))
    r=Emit()
    r.lines=["hia-asm.v2 hepta.hia.program.v9 belief_bank\n"]
    n,call,add,sub,mul,load,write,lt,sel,eq,shr=r.n,r.call,r.add,r.sub,r.mul,r.load,r.write,r.lt,r.sel,r.eq,r.shr
    def high(a,b):return sel(lt(a,b),b,a)
    def low(a,b):return sel(lt(a,b),a,b)
    def shl(a,b):return r.op("int.shl.checked",a,b)
    def div(a,b):return r.op("int.div.checked",a,b)
    def span(buf):
        size=r.put("buffer.len("+buf+")","usize")
        return r.put('int.cast('+size+') {"mode":"checked"}')
    def norm(val):
        s=n(9)
        for j in range(10,15):
            s=sel(lt(val,Q<<j),s,j)
        return s
    def finish(bits):
        name="finish"+str(bits)
        r.fn(name,"w:readbuf,u:readbuf,d:mutbuf,total:u64")
        scale=1<<bits
        origin={28:16,10:32}[bits]
        negative=[load("u",0),load("u",8)]
        first,second=load("u",origin),load("u",origin+8)
        coeff=[load("w",8*j) for j in range(8)]
        pos=neg=n(0)
        def accumulate(i,key,is_neg):
            nonlocal pos,neg
            y=mul(key,coeff[i])
            negative_flag=eq(is_neg,1 if SIGNS[i]==1 else 0)
            pos=add(pos,sel(negative_flag,0,y))
            neg=add(neg,sel(negative_flag,y,0))
        accumulate(0,first,negative[0])
        accumulate(1,second,negative[1])
        denom=shr("total",14) if bits==28 else "total"
        delta=shr(denom,1)
        def ratio(k):
            return div(add(shl(k,14 if bits==28 else 10),delta),denom)
        for ii,model in enumerate((0,1,3,7)):
            up,down=load("d",32*model),load("d",32*model+8)
            if ii<2:
                m=ratio(sub(high(up,down),low(up,down)))
                accumulate(ii+2,m,sel(lt(up,down),1,0))
            a=ratio(add(up,down))
            product=shr(add(mul(a,first),scale//2),bits)
            accumulate(ii+4,product,negative[0])
        write("d",384+(origin-16),pos)
        write("d",392+(origin-16),neg)
        r.ret(0);r.end()
    for bits in modes:finish(bits)
    r.fn("bank","w:readbuf,u:readbuf,d:mutbuf","u32")
    lw,lu,ld=span("w"),span("u"),span("d")
    sizes=r.AND(r.AND(eq(lw,256),eq(ld,416)),r.OR(eq(lu,560),r.OR(eq(lu,816),eq(lu,1072))))
    zero=n(0);start=n(48)
    r.line("  branch "+sizes+" next(w,u,d,"+start+","+zero+","+zero+","+lu+") reject()")
    r.line("block next(a:readbuf,b:readbuf,c:mutbuf,t:u64,j:u64,peak:u64,length:u64)")
    obs=load("b","t")
    addr=add(64,mul("j",16))
    accuracy,h=load("a",addr),load("a",add(addr,8))
    px=sel(eq(obs,1),accuracy,sub(100,accuracy))
    z=mul("j",32)
    places=[add(z,k*8) for k in range(4)]
    first=eq("t",48)
    u,v,i,k=[sel(first,Q//2 if index<2 else 0,load("c",ptr)) for index,ptr in enumerate(places)]
    hh=sub(100,h)
    x=mul(px,add(mul(hh,u),mul(h,v)))
    y=mul(sub(100,px),add(mul(h,u),mul(hh,v)))
    separate=eq(h,0)
    mass=add(x,y)
    sx=norm(sel(separate,mul(2,x),mass))
    sy=norm(sel(separate,mul(2,y),mass))
    ei,ek=add(i,sx),add(k,sy)
    for slot,value in zip(places,[shr(x,sx),shr(y,sy),ei,ek]):write("c",slot,value)
    end=eq("j",11)
    jnext=sel(end,0,add("j",1))
    tnext=sel(end,add("t",8),"t")
    largest=high("peak",high(ei,ek))
    z0=n(0)
    r.line("  branch "+lt(tnext,"length")+" next(a,b,c,"+tnext+","+jnext+","+largest+
           ",length) align(a,b,c,"+largest+","+z0+","+z0+")")
    r.line("block align(f:readbuf,g:readbuf,m:mutbuf,best:u64,at:u64,total:u64)")
    pos=mul("at",32)
    z="total"
    for ix in (0,8):
        key=add(pos,ix)
        q=load("m",key)
        gap=sub("best",load("m",add(key,16)))
        v=shr(q,low(gap,63))
        write("m",key,v)
        z=add(z,v)
    step=add("at",1)
    r.line("  branch "+lt(step,12)+" align(f,g,m,best,"+step+","+z+") finish(f,g,m,"+z+")")
    r.line("block finish(ww:readbuf,uu:readbuf,dd:mutbuf,s:u64)")
    for bits in modes:call("finish"+str(bits),"ww","uu","dd","s")
    r.ret(r.put("const 0","u32"))
    r.line("block reject()");r.ret(r.put("const 1","u32"));r.end()
    return "\n".join(r.lines)
