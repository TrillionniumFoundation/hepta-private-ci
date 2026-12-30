"""Single HIA v9 Core for a fixed 946-row trunk, three controls and a count-only selector."""
from hashlib import sha256
from functools import lru_cache
import numpy as np
if __package__:
    from . import hia_readout_ids as old
else:
    import hia_readout_ids as old

v=old.v
need=v.need
PAD=982
BATCH=256
BASE=946
COLUMNS=((48,52,23),(50,30,32),(21,53,59))


class Code:
    def __init__(self,prefix):
        self.ops=[]
        self.prefix=prefix

    def op(self,operation,*inputs,**attrs):
        k=f"{self.prefix}_{len(self.ops)}"
        kind="bool" if operation.startswith(("compare.","bool.")) else "i64"
        self.ops.append(dict(op=operation,args=list(inputs),out=[v.typed(k,kind)],attrs=attrs))
        return k

    def const(self,n):
        return self.op("const",value=n)

    def guard(self,x,bound):
        return self.op("call",x,function="check"+str(bound))


def check(upper):
    code=Code("g")
    a=code.op("compare.ge","x",code.const(0))
    b=code.op("compare.lt","x",code.const(upper+1))
    valid=code.op("bool.and",a,b)
    branch={"op":"branch","cond":valid,"then":dict(target="ok",args=["x"]),
            "else":dict(target="bad",args=[])}
    blocks=[dict(id="entry",params=[v.typed("x")],ops=code.ops,term=branch),
            dict(id="ok",params=[v.typed("y")],ops=[],term=dict(op="ret",values=["y"])),
            dict(id="bad",params=[],ops=[],term=dict(op="trap",code="bounds"))]
    return dict(name="check"+str(upper),params=[v.typed("x")],returns=["i64"],
                effects=["trap"],entry="entry",blocks=blocks)


def lookup(parent):
    need(type(parent) is np.ndarray and parent.shape==(BASE,60) and parent.dtype==np.dtype("<i8")
         and parent.min()>=-12 and parent.max()<=12,"parent field")
    frozen=parent.tolist()
    blocks=[]

    def make(left,right):
        i=len(blocks)
        name="entry" if i==0 else "n"+str(i)
        x="key"+str(i)
        fields=[f"a{i}_{k}" for k in range(3)] if right>BASE else []
        c=Code("node"+str(i))
        row=dict(id=name,params=[v.typed(y) for y in [x]+fields],ops=c.ops)
        blocks.append(row)
        if right-left==1:
            if left<0 or left>PAD:
                row["term"]=dict(op="trap",code="bounds")
            else:
                if left<BASE:
                    regs={a:c.const(a) for a in sorted(set(frozen[left]))}
                    answer=[regs[a] for a in frozen[left]]
                else:
                    zero=c.const(0)
                    answer=[zero]*60
                    if left<PAD:
                        family=(left-BASE)//3%3
                        op=(left-BASE)%3
                        val=fields[op]
                        half=c.op("int.div.checked",val,c.const(2))
                        lower=c.op("int.sub.checked",zero,half)
                        for j,idx in enumerate(COLUMNS[family]):
                            answer[idx]=val if j==op else lower
                row["term"]=dict(op="ret",values=answer)
        else:
            middle=(left+right)//2
            flag=c.op("compare.lt",x,c.const(middle))
            def edge(lo,hi):
                return dict(target=make(lo,hi),args=[x]+(fields if hi>BASE else []))
            row["term"]={"op":"branch","cond":flag,"then":edge(left,middle),"else":edge(middle,right)}
        return name
    make(-1,PAD+2)
    need(len(blocks)==1969,"tree size")
    return dict(name="lookup",params=blocks[0]["params"],returns=["i64"]*60,effects=["trap"],
                entry="entry",blocks=blocks)


def selector():
    """Uses only the two panels' raw counts. Return suggested, gated, successor and all witnesses."""
    c=Code("eval")
    inputs=["operation","a0","a1","a2"]
    target=c.guard("operation",2)
    prior=[c.guard(a,12) for a in inputs[1:]]
    zero,six=c.const(0),c.const(6)
    options=[]
    for phase in ("train","audit"):
        values=[]
        for j in range(13):
            keys=[f"{phase}_{j}_{term}" for term in ("wrong","unknown","good")]
            inputs.extend(keys)
            wrong,unknown,good=[c.guard(k,65536) for k in keys]
            score=c.op("int.sub.checked",good,c.op("int.mul.checked",six,wrong))
            base,errors,others=values[0][:3] if values else (score,wrong,unknown)
            improve=c.op("compare.gt",score,base)
            few=c.op("compare.ge",errors,wrong)
            safe=c.op("compare.ge",others,unknown)
            permitted=c.op("bool.and",improve,c.op("bool.and",few,safe))
            values.append((score,wrong,unknown,permitted))
        options.append(values)
    first,second=options
    name=zero
    best,err=first[0][:2]
    accepted=zero
    for j in range(1,13):
        score,wrong,_,permitted=first[j]
        prefer=c.op("bool.or",c.op("compare.gt",score,best),
                    c.op("bool.and",c.op("compare.eq",score,best),c.op("compare.lt",wrong,err)))
        win=c.op("bool.and",permitted,prefer)
        idx=c.const(j)
        name=c.op("select",win,idx,name)
        accepted=c.op("select",win,c.op("select",second[j][3],idx,zero),accepted)
        best=c.op("select",win,score,best)
        err=c.op("select",win,wrong,err)
    next_state=[c.op("select",c.op("compare.eq",target,c.const(j)),accepted,prior[j]) for j in range(3)]
    one=c.const(1)
    evidence=[c.op("select",row[3],one,zero) for panel in options for row in panel]
    scores=[row[0] for panel in options for row in panel]
    return v.function("edit",inputs,c.ops,[name,accepted]+next_state+evidence+scores)


def graph(parent):
    first=lookup(parent)
    reducer=v.graph(8,1)["functions"][0]
    inner=reducer["blocks"][0]
    addresses=[v.typed("id"+str(i)) for i in range(8)]
    fields=["f0","f1","f2"]
    load=[dict(op="call",args=[a["name"]]+fields,attrs=dict(function="lookup"),
               out=inner["params"][60*i:60*i+60]) for i,a in enumerate(addresses)]
    inner["params"]=addresses+[v.typed(k) for k in fields]
    reducer["params"]=inner["params"]
    inner["ops"]=load+inner["ops"]
    batch=Code("request")
    controls=[batch.guard(x,12) for x in fields]
    args=list(fields)
    out=[]
    for i in range(BATCH):
        a=[f"x{i}_{j}" for j in range(8)]
        r=[f"y{i}_{j}" for j in range(64)]
        args.extend(a)
        batch.ops.append(dict(op="call",args=a+controls,out=[v.typed(x) for x in r],
                              attrs=dict(function="reduce")))
        out.extend(r)
    entry=v.function("batch",args,batch.ops,out)
    return dict(module="hcsn_field",schema=v.SCHEMA_V9,exports=["batch","edit"],
                functions=[check(2),check(12),check(65536),first,reducer,entry,selector()])


def identity(core):
    return sha256(core.canonical_bytes).hexdigest()


def execute(core,name,data):
    r=v.execute_program(core,name,data)
    need(r["status"]=="returned" and r["word_bits"]==64 and r["resources"]["peak_bytes"]==0
         and r["claims"]["finite_core_execution"] and r["program_sha256"]==identity(core),"execution")
    return r


def edit(core,alpha,op,proposal,audit):
    need(len(alpha)==3 and len(proposal)==len(audit)==13,"control dimensions")
    raw=[op,*alpha]
    for panel in (proposal,audit):
        for row in panel:
            need(len(row)==3,"send only three counts")
            raw.extend(row)
    report=execute(core,"edit",raw)
    y=report["values"]
    need(len(y)==57,"result")
    return dict(suggest=y[0],use=y[1],state=y[2:5],masks=[y[5:18],y[18:31]],
                utility=[y[31:44],y[44:57]],steps=report["steps"])


def read(core,alpha,events):
    need(len(alpha)==3 and 1<=len(events)<=BATCH,"batch dimensions")
    selected=[v.active(a) for a in events]
    data=list(alpha)+[x for a in selected for x in a+(PAD,)*(8-len(a))]
    data.extend([PAD]*(8*(BATCH-len(selected))))
    report=execute(core,"batch",data)
    y=np.asarray(report["values"],dtype="<i8").reshape(BATCH,64)
    need(not np.any(y[len(events):,:63]) and np.all(y[len(events):,63]==-1),"unused lanes")
    return y[:len(events)].copy(),report["steps"]
