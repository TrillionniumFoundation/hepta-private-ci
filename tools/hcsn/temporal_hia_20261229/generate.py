"""Generate HIA v9 SSA for a biased, nonnegative Q61 weighted mean."""
from itertools import count


def generate():
    fn="temporal_v2_step_be"
    lines=["hia-asm.v1 hepta.hia.program.v9 temporal_trace_v2",
           f"fn {fn}(v0:readbuf,v1:mutbuf) -> (u32) effects(read,write,trap) entry(entry)"]
    seq=count()
    def write(line):
        lines.append("  "+line)
    def block(name,types):
        names=["v"+str(next(seq)) for _ in types]
        lines.append("block "+name+"("+",".join(n+":"+t for n,t in zip(names,types))+")")
        return names
    def call(name,args):
        return name+"("+",".join(args)+")"
    def op(code,*args,kind="u64",attrs=""):
        a="v"+str(next(seq))
        write(a+":"+kind+" = "+call(code,args)+attrs)
        return a
    def k(value,kind="u64"):
        return op("const",kind=kind,attrs=' {"value":'+str(value)+'}')
    def cmp(code,a,b):
        return op("compare."+code,a,b,kind="bool")
    def both(a,b):
        return op("bool.and",a,b,kind="bool")
    def either(a,b):
        return op("bool.or",a,b,kind="bool")
    def choose(c,a,b):
        return op("select",c,a,b)
    def add(a,b):
        return op("int.add.checked",a,b)
    def sub(a,b):
        return op("int.sub.checked",a,b)
    def left(a,b):
        return op("int.shl.checked",a,b)
    def right(a,b):
        return op("int.shr.checked",a,b)
    def accept(condition,dest,args,error):
        write("branch "+condition+" "+call(dest,args)+" bad"+str(error)+"()")
    def constants():
        return k(0),k(1),k(32),k(2**32),k(2**32-1)
    def split(a):
        return [op("bit.and",a,mask),right(a,s)]
    def norm(a):
        return op("bit.and",a,mask)
    def widen(a,b):
        # Two normalized limbs per operand. Include the carry as a third limb.
        lo,hi=split(a)
        c,d=split(b)
        m,carry=split(add(lo,c))
        j,t=split(add(add(hi,d),carry))
        return [m,j,t]
    def add_product(acc,multiplicand,multiplier):
        # Add a full 3 by 2 limb product into a five-limb accumulator.
        for i,x in enumerate(multiplicand):
            carry=zero
            for j in range(5-i):
                b=op("int.mul.checked",x,multiplier[j]) if j<2 else zero
                acc[i+j],carry=split(add(add(acc[i+j],b),carry))
        return acc
    def shift(a,bit):
        ans=[]
        for n in a:
            low,bit=split(add(add(n,n),bit))
            ans.append(low)
        return ans

    rb,wb=block("entry",["readbuf","mutbuf"])
    def islen(buf,n):
        return cmp("eq",op("buffer.len",buf,kind="usize"),k(n,"usize"))
    accept(both(islen(rb,40),islen(wb,24)),"decode",[rb,wb],1)
    src,dst=block("decode",["readbuf","mutbuf"])
    x,y,d,t,e=[op("buffer.load.u64.be",src,k(i,"usize")) for i in range(0,40,8)]
    z=k(0)
    legal=either(either(cmp("eq",x,z),cmp("eq",x,op("bit.not",z))),
                 both(cmp("eq",x,k(1)),cmp("eq",y,z)))
    types=["mutbuf"]+["u64"]*5
    accept(legal,"drive",[dst,x,y,d,t,e],2)
    args=block("drive",types)
    biased=op("int.add.wrap",args[3],k(1<<27))
    accept(cmp("le",biased,k(1<<28)),"tau",args[:3]+[biased]+args[4:],3)
    args=block("tau",types)
    accept(both(cmp("ne",args[4],k(0)),cmp("le",args[4],k(86400000000))),"elapsed",args,4)
    args=block("elapsed",types)
    accept(cmp("ne",args[5],k(0)),"product",args,5)

    out,hi,lo,drive,tau,dt=block("product",types)
    zero,one,s,base,mask=constants()
    x=split(lo)+[op("int.add.wrap",hi,one)]
    target=[zero,norm(left(drive,k(5))),right(drive,k(27))]
    num=add_product([zero]*5,x,split(tau))
    num=add_product(num,target,split(dt))
    den=widen(tau,dt)
    write("jump "+call("divide",[out,k(130)]+num+den+[zero]*6))
    args=block("divide",["mutbuf"]+["u64"]*15)
    out,counter=args[:2]
    num,den,q,r=args[2:7],args[7:10],args[10:13],args[13:]
    zero,one,s,base,mask=constants()
    idx=sub(counter,one)
    word=right(idx,k(5))
    slot=num[0]
    for i in range(1,5):
        slot=choose(cmp("eq",word,k(i)),num[i],slot)
    bit=op("bit.and",right(slot,op("bit.and",idx,k(31))),one)
    doubled=shift(r,bit)
    trial=[]
    borrow=zero
    for a,b in zip(doubled,den):
        t=sub(sub(add(a,base),b),borrow)
        trial.append(norm(t))
        borrow=choose(cmp("lt",t,base),one,zero)
    ge=cmp("eq",borrow,zero)
    nxt=[choose(ge,a,b) for a,b in zip(trial,doubled)]
    quot=shift(q,choose(ge,one,zero))
    done=cmp("eq",idx,zero)
    write("branch "+done+" "+call("roundout",[out]+quot+nxt)+" "+
          call("divide",[out,idx]+num+den+quot+nxt))

    out,a,b,c,i,j,y=block("roundout",["mutbuf"]+["u64"]*6)
    zero,one,s,base,mask=constants()
    nz=cmp("ne",op("bit.or",i,op("bit.or",j,y)),zero)
    correction=choose(both(cmp("eq",c,zero),nz),one,zero)
    a,carry=split(add(a,correction))
    b,carry=split(add(b,carry))
    c=add(c,carry)
    hi=op("int.sub.wrap",c,one)
    lo=op("bit.or",left(b,s),a)
    residue=op("bit.or",op("bit.and",b,k(31)),a)
    ceil=both(cmp("eq",c,zero),cmp("ne",residue,zero))
    biased=add(add(left(c,k(27)),right(b,k(5))),choose(ceil,one,zero))
    projected=op("int.sub.wrap",biased,k(1<<27))
    for j,v in enumerate([hi,lo,projected]):
        write("_ = "+call("buffer.store.u64.be",[out,k(8*j,"usize"),v]))
    write("ret("+k(0,"u32")+")")
    for status in range(1,6):
        block("bad"+str(status),[])
        write("ret("+k(status,"u32")+")")
    lines.append("end")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    print(generate(),end="")
