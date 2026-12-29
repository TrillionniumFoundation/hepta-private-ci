"""Emit the straight-line HIA v9 kernels. Symbolic operation names document the wire."""
import json
from pathlib import Path


class Function:
    def __init__(self,name,frames):
        self.source=[]
        self.values={}
        self.counter=0
        self.constants={}
        formal=",".join(f"{n}0:{kind}" for n,kind,length in frames)
        actual=",".join(f"{n}:{kind}" for n,kind,length in frames)
        self.source.extend([f"fn {name}({formal}) -> (u32) effects(read,write,trap) entry(check)",
                            f"block check({formal})"])
        tests=[self.equal(self.ins("usize",f"buffer.len({n}0)"),self.const(length*8,"usize"))
               for n,kind,length in frames]
        args=",".join(n+"0" for n,kind,length in frames)
        self.source.append(f"  branch {self.both(*tests)} body({args}) bad()")
        self.source.append(f"block body({actual})")
        self.constants.clear()

    def ins(self,typ,rhs,label=None):
        self.counter+=1
        tag=label or f"v{self.counter}"
        if tag in self.values:
            raise ValueError(tag)
        self.source.append(f"  {tag}:{typ} = {rhs}")
        self.values[tag]=typ
        return tag

    def const(self,value,typ="u64"):
        k=typ,value
        if k not in self.constants:
            self.constants[k]=self.ins(typ,"const() "+json.dumps(dict(value=value),separators=(",",":")))
        return self.constants[k]

    def load(self,source,n,label=None):
        return self.ins("u64",f"buffer.load.u64.le({source},{self.const(8*n,'usize')})",label)

    def cast(self,x,typ):
        return self.ins(typ,f'int.cast({x}) {{"mode":"wrap"}}')

    def cmp(self,a,op,b,label=None):
        if type(b) is int:
            b=self.const(b,self.values[a])
        return self.ins("bool",f"compare.{op}({a},{b})",label)

    def equal(self,a,b):
        return self.cmp(a,"eq",b)

    def logic(self,op,seq):
        out=seq[0]
        for item in seq[1:]:
            out=self.ins("bool",f"bool.{op}({out},{item})")
        return out

    def both(self,*args):
        return self.logic("and",args)

    def either(self,*args):
        return self.logic("or",args)

    def choose(self,cond,yes,no,label=None):
        if type(yes) is int:
            yes=self.const(yes)
        if type(no) is int:
            no=self.const(no)
        if self.values[yes]!=self.values[no]:
            raise ValueError((yes,no))
        return self.ins(self.values[yes],f"select({cond},{yes},{no})",label)

    def bit(self,word,i):
        flag=self.const(1<<i)
        masked=self.ins("u64",f"bit.and({word},{flag})")
        return self.equal(masked,flag)

    def write(self,target,values,offset=0):
        for i,x in enumerate(values,offset):
            at=self.const(i*8,"usize")
            v=self.const(x) if type(x) is int else x
            if self.values[v]!="u64":
                v=self.cast(v,"u64")
            self.source.append(f"  _ = buffer.store.u64.le({target},{at},{v})")

    def finish(self,status):
        rc=self.const(status,"u32") if type(status) is int else status
        self.source.extend([f"  ret({rc})","block bad()",
                            '  fail:u32 = const() {"value":2}',"  ret(fail)","end"])
        return "\n".join(self.source)


def dispatch():
    f=Function("route",[("frame","readbuf",36),("req","readbuf",18),("reply","mutbuf",18)])
    scope=[f.load("frame",i) for i in range(7)]
    same=f.both(*(f.equal(f.load("req",i),v) for i,v in enumerate(scope)))
    layout=f.load("frame",7,"physical_order")
    meta=("family","role","legal","available","now","expiry","budget","cost0","cost1","cost2","cost3")
    family,role,legal,available,now,expiry,budget,*cost=[f.load("req",i,n) for i,n in enumerate(meta,7)]
    shape=[f.cmp(v,"gt",0) for v in scope[:3]]
    shape.extend([f.equal(layout,0x00010203050406),f.cmp(legal,"lt",16),f.cmp(available,"lt",16),
                  f.either(*(f.cmp(v,"gt",0) for v in scope[3:]))])
    values=[]
    words=[]
    limit=8<<24
    for i in range(28):
        raw=f.load("frame",8+i,f"raw{i}")
        words.append(raw)
        signed=f.cast(raw,"i64")
        inside=f.both(f.cmp(signed,"ge",-limit),f.cmp(signed,"le",limit))
        shape.append(inside)
        values.append(f.choose(inside,signed,f.const(0,"i64")))
    valid=f.both(*shape)
    families=[f.cmp(family,"eq",i,n) for i,n in enumerate(
        ("perc","mem","pred","ctrl","act","verify","learn"))]
    roles=[f.cmp(role,"eq",i,n) for i,n in enumerate(
        ("representation","memoryread","predictor","value","decision","planner",
         "router","actionproposal","evaluator","plasticity","communication"))]
    # Cell spelling ACT precedes VERIFY. Stem stores VERIFY before ACT.
    phys=(0,1,2,3,5,4,6)
    allowed=[(0,),(1,),(2,),(3,4,5,6),(7,),(8,),(9,)]
    binding=f.either(*(f.both(families[j],f.either(roles[10],*(roles[k] for k in group)))
                       for j,group in enumerate(allowed)))
    fresh=f.cmp(now,"le",expiry,"on_time")
    admitted=f.both(valid,same,fresh,binding)
    actionable=f.both(admitted,families[4],roles[7])
    which=f.const(7)
    scores=[f.const(0)]*4
    for j in range(7):
        selected=f.both(admitted,families[j])
        which=f.choose(selected,phys[j],which)
        scores=[f.choose(selected,words[4*phys[j]+k],s) for k,s in enumerate(scores)]

    # Track top two values with a zero reserve. A tie has zero margin.
    top=second=f.const(0,"i64")
    pick=f.const(4)
    mask=f.const(0)
    for i in range(4):
        criterion=f.both(actionable,f.bit(legal,i),f.bit(available,i),
                         f.cmp(cost[i],"le",budget),f.cmp(values[16+i],"gt",0))
        active=f.choose(criterion,1<<i,0)
        mask=f.ins("u64",f"bit.or({mask},{active})")
        candidate=f.choose(criterion,values[20+i],f.const(0,"i64"))
        better=f.cmp(candidate,"gt",top)
        runner=f.choose(better,top,candidate)
        second=f.choose(f.cmp(runner,"gt",second),runner,second)
        top=f.choose(better,candidate,top)
        pick=f.choose(better,i,pick)
    delta=f.ins("i64",f"int.sub.checked({top},{second})","gap")
    proposal=f.both(actionable,f.cmp(delta,"ge",671089))
    reason=f.choose(proposal,0,6)
    for check,code in [(f.cmp(mask,"gt",0),5),(actionable,4),(binding,1),(fresh,3),(same,2),(valid,7)]:
        reason=f.choose(check,reason,code)
    out=[0,f.choose(admitted,1,0),which,*scores,mask,f.choose(proposal,pick,4),
         reason,f.choose(proposal,1,0)]
    out.extend(f.choose(proposal,v,0) for v in scope)
    f.write("reply",out)
    return f.finish(0)


def feedback():
    f=Function("settle",[("ticket","mutbuf",18),("current","readbuf",7),
                         ("feedback","readbuf",9),("receipt","mutbuf",4)])
    checked=[f.equal(f.load("ticket",i),x) for i,x in
             ((0,0),(1,1),(2,5),(9,0),(10,1))]
    for i in range(7):
        v=f.load("ticket",11+i)
        checked.extend([f.equal(v,f.load("current",i)),f.equal(v,f.load("feedback",i))])
    choice=f.load("ticket",8,"proposal")
    observed=f.load("feedback",7,"observed")
    outcome=f.load("feedback",8,"outcome")
    mask=f.load("ticket",7,"mask")
    checked.extend([f.equal(choice,observed),f.cmp(outcome,"le",1),f.cmp(mask,"lt",16),
                    f.either(*(f.both(f.equal(choice,i),f.bit(mask,i)) for i in range(4)))])
    ok=f.both(*checked)
    pending=f.choose(ok,0,f.load("ticket",10))
    f.write("ticket",[pending],10)
    f.write("receipt",[0,f.choose(ok,1,0),f.choose(ok,outcome,0),f.choose(ok,choice,4)])
    return f.finish(f.choose(ok,f.const(0,"u32"),f.const(1,"u32")))


def source():
    return ("hia-asm.v1 hepta.hia.program.v9 causal_control\n"+dispatch()+"\n"+feedback()+"\n").encode()


if __name__=="__main__":
    Path(__file__).with_name("control.hepta").write_bytes(source())
