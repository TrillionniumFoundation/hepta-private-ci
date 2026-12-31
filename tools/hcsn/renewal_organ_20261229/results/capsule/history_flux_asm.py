"""Generate an HIA v9 three-channel Q24 flux evaluator using checked u64 operations."""
def generate():
    T=1<<32;B=1<<59;Q=1<<24
    lines=["hia-asm.v1 hepta.hia.program.v9 hcsn_flux96",
           "fn flux96(x:readbuf,y:mutbuf) -> (u32) effects(read,write,trap) entry(start)"]
    env={}
    def block(label,params):
        env.clear()
        lines.append("block "+label+"("+",".join(n+":"+k for n,k in params)+")")
        return [n for n,k in params]
    def emit(t,expr):
        var="z"+str(len(lines))
        lines.append("  "+var+":"+t+" = "+expr)
        return var
    def value(n,t="u64"):
        if isinstance(n,str):return n
        if (n,t)not in env:
            env[n,t]=emit(t,'const() {"value":'+str(n)+'}')
        return env[n,t]
    def op(name,a,b,t="u64",out=None):
        return emit(out or t,name+"("+value(a,t)+","+value(b,t)+")")
    def add(a,b,t="u64"):return op("int.add.checked",a,b,t)
    def sub(a,b,t="u64"):return op("int.sub.checked",a,b,t)
    def mul(a,b):return op("int.mul.checked",a,b)
    def div(a,b):return op("int.div.checked",a,b)
    def rem(a,b):return op("int.rem.checked",a,b)
    def eq(a,b,t="u64"):return op("compare.eq",a,b,t,"bool")
    def lt(a,b,t="u64"):return op("compare.lt",a,b,t,"bool")
    def le(a,b,t="u64"):return op("compare.le",a,b,t,"bool")
    def both(a,b):return op("bool.and",a,b,"bool")
    def either(a,b):return op("bool.or",a,b,"bool")
    def select(c,a,b,t="u64"):
        return emit(t,"select("+c+","+value(a,t)+","+value(b,t)+")")
    def cast(a,t):return emit(t,'int.cast('+a+') {"mode":"wrap"}')
    def idx(i):return value(i,"usize")
    def load(x,i):return emit("u64","buffer.load.u64.le("+x+","+idx(i)+")")
    def jump(label,params):
        return label+"("+",".join(value(z)for z in params)+")"
    def branch(test,yes,yp,no,np):
        lines.append("  branch "+test+" "+jump(yes,yp)+" "+jump(no,np))
    def ret(status):lines.append("  ret("+value(status,"u32")+")")
    def scale(a,b):
        al,ah=rem(a,T),div(a,T)
        bl,bh=rem(b,T),div(b,T)
        s=add(mul(al,bh),div(mul(al,bl),T))
        t=add(mul(ah,bl),rem(s,T))
        high=add(add(mul(ah,bh),div(s,T)),div(t,T))
        return add(mul(high,32),div(rem(t,T),1<<27))
    def wide(a,b):
        al,ah=rem(a,T),div(a,T)
        bl,bh=rem(b,T),div(b,T)
        p=mul(al,bl)
        s=add(mul(al,bh),div(p,T))
        t=add(mul(ah,bl),rem(s,T))
        hi=add(add(mul(ah,bh),div(s,T)),div(t,T))
        return [rem(p,T),rem(t,T),rem(hi,T),div(hi,T)]
    def plus(X,Y):
        v=[];carry=0
        for j in range(4):
            z=add(add(X[j],Y[j]),carry)
            if j<3:carry=div(z,T)
            v.append(rem(z,T))
        return v
    def minus(X,Y):
        v=[];borrow=0
        for j in range(4):
            z=sub(sub(add(X[j],T),Y[j]),borrow)
            if j<3:borrow=sub(1,div(z,T))
            v.append(rem(z,T))
        return v
    def less(X,Y):
        ok=lt(X[0],Y[0])
        for j in range(1,4):
            ok=either(lt(X[j],Y[j]),both(eq(X[j],Y[j]),ok))
        return ok
    def unpack(X):
        return [X[i:i+4]for i in range(0,len(X),4)]
    def flatten(X):
        return [v for group in X for v in group]
    def off(i,j):
        return i if j==0 else add(i,j*8,"usize")
    def fields(x,i):
        return [load(x,off(i,j))for j in range(6)]
    def cost(row,u,neg):
        return plus(wide(row[0],2048*Q),wide(u,select(neg,sub(B,row[1]),row[1])))
    def exponent(d):
        cutoff=both(eq(d[3],0),lt(d[2],1<<25))
        z=add(add(mul(rem(d[2],1<<25),1<<34),mul(d[1],4)),div(d[0],1<<30))
        p=v=B
        for j in range(1,21):
            p=div(scale(p,z),j)
            v=sub(v,p)if j%2 else add(v,p)
        for _ in range(6):v=scale(v,v)
        return select(cutoff,v,0)
    def lim(name,count):return [(name+str(i),"u64")for i in range(count)]
    def nearest(v):
        n,r=div(v,1<<35),rem(v,1<<35)
        take=either(lt(1<<34,r),both(eq(r,1<<34),eq(rem(n,2),1)))
        return add(n,select(take,1,0))
    def write(y,j,v):
        pos=idx(j*8)
        lines.append("  _ = buffer.store.u64.le("+y+","+pos+","+v+")")
    block("start",[("x","readbuf"),("y","mutbuf")])
    good=both(eq(emit("usize","buffer.len(x)"),4616,"usize"),eq(emit("usize","buffer.len(y)"),48,"usize"))
    branch(good,"read",["x","y"],"bad",[])
    x,y=block("read",[("rx","readbuf"),("ry","mutbuf")])
    v=load(x,0)
    # Signed Q24 input arrives as a two's complement word. Unsigned subtraction wraps only here and at output.
    neg=lt((1<<63)-1,v)
    mag=select(neg,op("int.sub.wrap",0,v),v)
    branch(le(mag,10000*Q),"validate",[x,y,idx(8),mag,neg]+[T-1]*4+[0],"bad",[])
    def state(p):
        return [(p+"x","readbuf"),(p+"y","mutbuf"),(p+"index","usize"),(p+"mag","u64"),(p+"negative","bool")]+lim(p+"best",4)
    x,y,i,u,neg,*args=block("validate",state("v")+[("vtotal","u64")])
    best=args[:4]
    row=fields(x,i)
    valid=le(row[0],150*(1<<48))
    for a in [row[1],*row[3:]]:valid=both(valid,le(a,B))
    valid=both(valid,both(le(B//4,row[2]),le(row[2],11*B)))
    ceiling=add(args[4],add(div(row[2],B),select(eq(rem(row[2],B),0),0,1)))
    valid=both(valid,le(ceiling,511))
    branch(valid,"first",[x,y,i,u,neg,*best,row[0],row[1],ceiling],"bad",[])
    x,y,i,u,neg,*args=block("first",state("f")+lim("fc",3))
    best=args[:4];v=cost(args[4:],u,neg)
    update=less(v,best)
    best=[select(update,a,b)for a,b in zip(v,best)]
    nxt=add(i,48,"usize")
    branch(lt(nxt,4616,"usize"),"validate",[x,y,nxt,u,neg,*best,args[6]],"sum",[x,y,idx(8),u,neg,*best]+[0]*32)
    x,y,i,u,neg,*args=block("sum",state("s")+lim("sum",32))
    best=args[:4];old=unpack(args[4:])
    row=fields(x,i)
    w=scale(exponent(minus(cost(row,u,neg),best)),row[2])
    f=row[3:]
    terms=[wide(w,t)for t in [1,row[1],*f,*[scale(row[1],v)for v in f]]]
    total=[plus(a,b)for a,b in zip(old,terms)]
    nxt=add(i,48,"usize")
    branch(lt(nxt,4616,"usize"),"sum",[x,y,nxt,u,neg,*best,*flatten(total)],"normalize",[y,*flatten(total)])
    y,*args=block("normalize",[("ny","mutbuf")]+lim("nn",32))
    t=args[:4]
    d=[0,mul(rem(t[0],32),1<<27),add(div(t[0],32),mul(rem(t[1],32),1<<27)),add(div(t[1],32),mul(t[2],1<<27))]
    lines.append("  jump "+jump("divide",[y,*d,*args[4:],B]+[0]*7))
    y,*args=block("divide",[("dy","mutbuf")]+lim("den",4)+lim("num",28)+[("bit","u64")]+lim("ans",7))
    den=args[:4];nums=unpack(args[4:32]);bit=args[32];q=args[33:]
    new=[];qs=[]
    for x,v in zip(nums,q):
        small=less(x,den)
        new.append(minus(x,[select(small,0,a)for a in den]))
        qs.append(add(v,select(small,0,bit)))
    half=[add(div(den[j],2),mul(rem(den[j+1],2),T//2))for j in range(3)]+[div(den[3],2)]
    branch(lt(1,bit),"divide",[y,*half,*flatten(new),div(bit,2),*qs],"finish",[y,*qs])
    y,s,*values=block("finish",[("ey","mutbuf"),("slope","u64")]+lim("mom",6))
    for j in range(3):
        val=values[j]
        write(y,j,nearest(val))
        a,b=scale(val,s),values[j+3]
        neg=lt(a,b)
        g=nearest(sub(select(neg,b,a),select(neg,a,b)))
        write(y,j+3,select(neg,op("int.sub.wrap",0,g),g))
    ret(0)
    block("bad",[])
    ret(1)
    lines.append("end")
    return "\n".join(lines)+"\n"

if __name__=="__main__":print(generate(),end="")
