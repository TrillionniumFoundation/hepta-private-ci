"""A frozen HIA v9 model whose only invocation arguments are 8 event IDs per example."""
from hashlib import sha256
import numpy as np
if __package__:
    from . import hia_readout as v
else:
    import hia_readout as v

PAD=982
LIMIT=256
need=v.need


def build_core(table,batch):
    need(type(batch) is int and 1<=batch<=LIMIT,"batch")
    rows=v.rows(table)+((0,)*60,)
    blocks=[]

    def node(lo,hi):
        ident=len(blocks)
        name="entry" if ident==0 else "n"+str(ident)
        x="key"+str(ident)
        ops=[]
        block=dict(id=name,params=[v.typed(x)],ops=ops)
        blocks.append(block)
        def add(op,reg,kind,args,**attrs):
            target=reg+str(ident)
            ops.append(dict(op=op,args=args,out=[v.typed(target,kind)],attrs=attrs))
            return target
        if hi-lo==1:
            if lo<0 or lo>PAD:
                block["term"]=dict(op="trap",code="bounds")
            else:
                names={a:add("const","a"+str(i)+"_","i64",[],value=a)
                       for i,a in enumerate(sorted(set(rows[lo])))}
                block["term"]=dict(op="ret",values=[names[a] for a in rows[lo]])
        else:
            mid=(lo+hi)//2
            threshold=add("const","b","i64",[],value=mid)
            cond=add("compare.lt","t","bool",[x,threshold])
            block["term"]={"op":"branch","cond":cond,"then":{"target":node(lo,mid),"args":[x]},
                           "else":{"target":node(mid,hi),"args":[x]}}
        return name

    node(-1,PAD+2)
    lookup=dict(name="lookup",params=[v.typed("key0")],returns=["i64"]*60,
                effects=["trap"],entry="entry",blocks=blocks)
    # Feed the same 60-class reducer from eight VM lookups, never from host-supplied scores.
    reduce=v.graph(8,1)["functions"][0]
    inner=reduce["blocks"][0]
    addresses=[v.typed("id"+str(i)) for i in range(8)]
    loads=[dict(op="call",args=[addresses[i]["name"]],attrs=dict(function="lookup"),
                out=inner["params"][60*i:60*i+60]) for i in range(8)]
    inner["params"]=addresses
    reduce["params"]=addresses
    inner["ops"]=loads+inner["ops"]
    parameters=[]
    results=[]
    ops=[]
    for n in range(batch):
        a=[f"q{n}_{i}" for i in range(8)]
        p=[f"y{n}_{i}" for i in range(v.RETURN_WIDTH)]
        parameters.extend(a)
        results.extend(p)
        ops.append(dict(op="call",args=a,out=[v.typed(x) for x in p],attrs=dict(function="reduce")))
    batched=v.function("batch",parameters,ops,results)
    return dict(schema=v.SCHEMA_V9,module="hcsn_address_readout",exports=["batch"],
                functions=[lookup,reduce,batched])


def program(table,batch):
    return v.verify_program(build_core(table,batch))


def arguments(events):
    need(1<=len(events)<=LIMIT,"input batch")
    rows=[v.active(a) for a in events]
    return [x for a in rows for x in a+(PAD,)*(8-len(a))]


def lookup_costs(table):
    # Invoked function entry, one terminator at each visited block, 2 ops per internal node.
    result=[]
    for key,row in enumerate(v.rows(table)+((0,)*60,)):
        lo,hi=-1,PAD+2
        d=0
        while hi-lo>1:
            mid=(lo+hi)//2
            if key<mid:
                hi=mid
            else:
                lo=mid
            d+=1
        result.append(1+1+3*d+len(set(row)))
    return result
