"""HIA V9 incumbent-relative transition with exact frozen count checks and forward-only versions."""
if __package__:
    from . import hia_field_eval as e
else:
    import hia_field_eval as e

f=e.f
v=f.v
need=f.need
CAP=65536
SOURCES=("main","alarm","calendar","lists","rotated","feedback")
CODES=("fixed","apply","veto","stale","mismatch","cap","target")


def counts(plan,source,op):
    entry=plan["settings"][SOURCES[source]]["log"][op]
    return [a for table in ("proposal","audit") for row in entry[table] for a in row[1:]]


def catalog(plan):
    """Constant table of raw triples only. No precomputed utility, mask, proposal or approved alpha."""
    blocks=[]
    def make(lo,hi):
        i=len(blocks)
        name="entry" if not i else "b"+str(i)
        key="k"+str(i)
        c=f.Code("t"+str(i))
        blk=dict(id=name,params=[v.typed(key)],ops=c.ops)
        blocks.append(blk)
        if hi-lo==1:
            raw=counts(plan,lo//3,lo%3)
            need(len(raw)==78 and all(type(x) is int and 0<=x<=CAP for x in raw),"triples")
            memo={a:c.const(a) for a in sorted(set(raw))}
            blk["term"]=dict(op="ret",values=[memo[a] for a in raw])
        else:
            mid=(lo+hi)//2
            test=c.op("compare.lt",key,c.const(mid))
            blk["term"]={"op":"branch","cond":test,"then":dict(target=make(lo,mid),args=[key]),
                         "else":dict(target=make(mid,hi),args=[key])}
        return name
    make(0,len(SOURCES)*3)
    return dict(name="catalog",params=blocks[0]["params"],returns=["i64"]*78,
                effects=["trap"],entry="entry",blocks=blocks)


class Builder(f.Code):
    def __init__(self):
        super().__init__("v")
        self.params=[]
        self.zero=self.const(0)
        self.one=self.const(1)
        self.limit=self.const(CAP)

    def arg(self,bound):
        k="arg"+str(len(self.params))
        self.params.append(k)
        return self.guard(k,bound)

    def state(self):
        return [self.arg(n) for n in (CAP,12,12,12)]

    def eq(self,a,b):
        return self.op("compare.eq",a,b)

    def both(self,a,b):
        return self.op("bool.and",a,b)

    def match(self,left,right):
        bits=[self.eq(a,b) for a,b in zip(left,right,strict=True)]
        while len(bits)>1:
            bits=[self.both(bits[i],bits[i+1]) if i+1<len(bits) else bits[i] for i in range(0,len(bits),2)]
        return bits[0]

    def mux(self,test,y,n):
        return self.op("select",test,y,n)

    def index(self,idx,data):
        out=data[0]
        for j,x in enumerate(data[1:],1):
            out=self.mux(self.eq(idx,self.const(j)),x,out)
        return out

    def finish(self,name,before,expect,target,code,extra):
        code=self.mux(self.eq(before[0],self.limit),self.const(5),code)
        code=self.mux(self.match(before,expect),code,self.const(3))
        write=self.eq(code,self.one)
        following=[self.op("int.add.checked",before[0],self.one),*target]
        out=[self.mux(write,x,y) for x,y in zip(following,before,strict=True)]
        return v.function(name,self.params,self.ops,[code]+out+extra)


def advance():
    c=Builder()
    current,expected=c.state(),c.state()
    source,op=c.arg(5),c.arg(2)
    key=c.op("int.add.checked",c.op("int.mul.checked",source,c.const(3)),op)
    args=[c.arg(CAP) for _ in range(78)]
    verified=["cnt"+str(j) for j in range(78)]
    c.ops.append(dict(op="call",args=[key],attrs=dict(function="catalog"),
                      out=[v.typed(k) for k in verified]))
    ok=c.match(args,verified)
    old=c.index(op,current[1:])
    six=c.const(6)
    panels=[]
    for start in (0,39):
        w,u,g=[args[start+k:start+39:3] for k in range(3)]
        scores=[c.op("int.sub.checked",a,c.op("int.mul.checked",six,b)) for a,b in zip(g,w)]
        baseline,errors,unknown=[c.index(old,col) for col in (scores,w,u)]
        rows=[]
        for j,(val,bad,other) in enumerate(zip(scores,w,u)):
            grow=c.op("compare.gt",val,baseline)
            fewer=c.op("compare.ge",errors,bad)
            safer=c.op("compare.ge",unknown,other)
            rows.append((val,bad,c.both(grow,c.both(fewer,safer))))
        panels.append((rows,baseline,errors))
    train,best,err=panels[0]
    check=panels[1][0]
    pick=old
    approved=c.zero
    for j,(score,wrong,eligible) in enumerate(train):
        higher=c.op("compare.gt",score,best)
        tie=c.both(c.eq(score,best),c.op("compare.lt",wrong,err))
        win=c.both(eligible,c.op("bool.or",higher,tie))
        pick=c.mux(win,c.const(j),pick)
        approved=c.mux(win,c.mux(check[j][2],c.one,c.zero),approved)
        best=c.mux(win,score,best)
        err=c.mux(win,wrong,err)
    code=c.mux(c.eq(pick,old),c.zero,c.mux(c.eq(approved,c.one),c.one,c.const(2)))
    code=c.mux(ok,code,c.const(4))
    target=[c.mux(c.eq(op,c.const(j)),pick,x) for j,x in enumerate(current[1:])]
    # Witnesses are diagnostics and do not authorize publication.
    extra=[old,pick]+[c.mux(k,c.one,c.zero) for rows,_,_ in panels for _,_,k in rows]
    return c.finish("advance",current,expected,target,code,extra)


def restore():
    c=Builder()
    current,expected,archive,request=[c.state() for _ in range(4)]
    ok=c.both(c.match(archive,request),c.op("compare.lt",archive[0],current[0]))
    code=c.mux(c.match(archive[1:],current[1:]),c.zero,c.one)
    code=c.mux(ok,code,c.const(6))
    return c.finish("restore",current,expected,archive[1:],code,[])


def graph(parent,plan):
    out=f.graph(parent)
    out["module"]="hcsn_generation"
    out["exports"]=["batch","advance","restore"]
    out["functions"]=[x for x in out["functions"] if x["name"]!="edit"]
    out["functions"]+=[f.check(5),catalog(plan),advance(),restore()]
    return out


def transition(core,method,live,request):
    need(method in ("advance","restore"),"method")
    r=f.execute(core,method,list(live)+list(request))
    y=r["values"]
    need(len(y)==(33 if method=="advance" else 5),"result arity")
    return dict(status=CODES[y[0]],state=y[1:5],witness=y[5:],ticks=r["steps"])
