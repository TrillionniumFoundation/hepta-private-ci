"""HIA V9 compiler. The only base material is the frozen parent and the two count panels."""
from functools import reduce
if __package__:
    from . import hia_generation as g
else:
    import hia_generation as g

v,f=g.v,g.f
N=13
WIDTH=1+6+N*8


class Code(g.Builder):
    def call(self,name,inputs,n):
        out=["call%d_%d"%(len(self.ops),j) for j in range(n)]
        self.ops.append(dict(op="call",args=inputs,attrs=dict(function=name),out=[v.typed(x) for x in out]))
        return out

    def bit(self,x):
        return self.mux(x,self.one,self.zero)

    def any(self,bits):
        return reduce(lambda x,y:self.op("bool.or",x,y),bits)

    def all(self,bits):
        return reduce(self.both,bits)

    def total(self,numbers):
        return reduce(lambda x,y:self.op("int.add.checked",x,y),numbers)

    def sign(self,x):
        return self.op("compare.lt",x,self.zero)

    def finish_fn(self,name,outputs):
        return v.function(name,self.params,self.ops,outputs)


def panel():
    # Six deltas for each candidate. Negative means improvement.
    c=Code()
    inc=c.arg(12)
    raw=["count"+str(j) for j in range(78)]
    c.params.extend(raw)
    six=c.const(6)
    cols=[]
    for b in (0,39):
        w,u,good=[raw[b+r:b+39:3] for r in range(3)]
        loss=[c.op("int.sub.checked",c.op("int.mul.checked",six,a),t) for a,t in zip(w,good)]
        for col in (loss,w,u):
            before=c.index(inc,col)
            cols.append([c.op("int.sub.checked",a,before) for a in col])
    output=[]
    for delta in zip(*cols):
        safe=c.all([c.op("compare.ge",c.zero,x) for x in delta])
        gain=c.any([c.sign(x) for x in delta])
        strict=c.both(c.sign(delta[0]),c.sign(delta[3]))
        output.extend([c.bit(safe),c.bit(gain),c.bit(strict),c.total(delta[::3])])
    return c.finish_fn("panel",output)


def joint():
    c=Code()
    op,old=c.arg(2),c.arg(12)
    raw=[]
    switched=[]
    for source in range(6):
        key=c.total([c.const(3*source),op])
        counts=c.call("catalog",[key],78)
        raw.append(c.call("panel",[old]+counts,52))
        # Prior single-source rule is diagnostic only. One common incumbent suffices.
        before=[c.zero,old,old,old]
        y=c.call("advance",before*2+[c.const(source),op]+counts,33)
        switched.append(c.index(op,y[2:5]))
    yes=c.eq(c.zero,c.zero)
    chosen=old
    unseen=yes
    best=c.zero
    masks=[]
    for k in range(N):
        rows=[x[4*k:4*k+4] for x in raw]
        ok,improve,strict=[[c.eq(a[j],c.one) for a in rows] for j in range(3)]
        truth=c.both(ok[5],improve[5])
        peer=c.both(ok[0],improve[0])
        slices=c.both(c.all(ok[:4]),c.any(improve[:4]))
        tp=c.both(truth,ok[0])
        full=c.both(truth,c.all(ok[:4]))
        control=c.both(full,ok[4])
        tighter=c.both(full,c.all(strict[:4]+strict[5:]))
        net=c.sign(c.total([r[3] for r in rows[:4]+rows[5:]]))
        masks.extend([c.bit(x) for x in [truth,peer,slices,tp,full,control,tighter,net]])
        # Permission is checked before tie-breaking. No source can compensate another.
        loss=rows[5][3]
        select=c.both(full,c.any([unseen,c.op("compare.lt",loss,best)]))
        chosen=c.mux(select,c.const(k),chosen)
        best=c.mux(select,loss,best)
        unseen=c.eq(c.mux(full,c.zero,c.bit(unseen)),c.one)
    return c.finish_fn("joint",[chosen]+switched+masks)


def merge():
    c=Code()
    live,expected=c.state(),c.state()
    op,pick=c.arg(2),c.arg(12)
    target=[c.mux(c.eq(op,c.const(k)),pick,x) for k,x in enumerate(live[1:])]
    code=c.mux(c.match(live[1:],target),c.zero,c.one)
    return c.finish("merge",live,expected,target,code,[])


def step():
    c=Code()
    live,expected=c.state(),c.state()
    op=c.arg(2)
    winner=c.call("joint",[op,c.index(op,live[1:])],WIDTH)[0]
    return c.finish_fn("step",c.call("merge",live+expected+[op,winner],5))


def domain(op):
    # Joint masks are shared across exactly the 169 settings of the two untouched coordinates.
    c=Code()
    inc=c.arg(12)
    fixed=c.const(op)
    votes=c.call("joint",[fixed,inc],WIDTH)
    result=list(votes)
    for x in range(N):
        for y in range(N):
            state=[c.const(x),c.const(y)]
            state.insert(op,inc)
            live=[c.zero]+state
            result.extend(c.call("merge",live*2+[fixed,votes[0]],5))
    return c.finish_fn("domain"+str(op),result)


def graph(parent,plan):
    out=g.graph(parent,plan)
    out["module"]="hcsn_joint"
    # A 256-lane readout with these extra routines would exceed the original V9 node budget.
    # One 36-lane call reads all dynamic rows. No VM limit or source is changed.
    batch=next(fn for fn in out["functions"] if fn["name"]=="batch")
    body=batch["blocks"][0]
    batch["params"]=body["params"]=batch["params"][:3+36*8]
    batch["returns"]=batch["returns"][:36*64]
    body["ops"]=body["ops"][:3+36]
    body["term"]["values"]=body["term"]["values"][:36*64]
    out["exports"]=["batch","step","domain0","domain1","domain2"]
    out["functions"]=[x for x in out["functions"] if x["name"]!="restore"]
    out["functions"]+=[panel(),joint(),merge(),step()]+[domain(j) for j in range(3)]
    return out
