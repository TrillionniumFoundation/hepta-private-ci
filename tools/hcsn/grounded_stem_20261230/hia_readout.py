"""HIA Core v9 event-row reduction, all 60 scores, stable argmax and acceptance."""
from functools import lru_cache
from hashlib import sha256
from time import monotonic_ns
import numpy as np
from hepta.hia_program import SCHEMA_V9, execute_program, verify_program

C=60
MAX_EVENTS=8
MAX_BATCH=16
MAX_WEIGHT=12
NROWS=982
RETURN_WIDTH=C+4


def need(ok,why):
    if not ok:
        raise ValueError(why)


def typed(name,kind="i64"):
    return {"name":name,"type":kind}


def function(name,params,body,answers):
    args=[typed(x) for x in params]
    return dict(name=name,params=args,returns=["i64"]*len(answers),effects=["trap"],entry="entry",
                blocks=[dict(id="entry",params=args,ops=body,term=dict(op="ret",values=answers))])


def graph(k,batch):
    need(type(k) is int and 0<=k<=MAX_EVENTS,"event count")
    need(type(batch) is int and 1<=batch<=MAX_BATCH,"batch")
    ops=[]
    def emit(op,*args,**attrs):
        reg="v"+str(len(ops))
        kind="bool" if op.startswith(("compare.","bool.")) else "i64"
        ops.append(dict(op=op,args=list(args),out=[typed(reg,kind)],attrs=attrs))
        return reg
    def constant(i):
        return emit("const",value=i)
    zero=constant(0)
    reject=constant(-1)
    runner=constant(-MAX_EVENTS*MAX_WEIGHT-1)
    minimum=constant(5)
    gap=constant(2)
    args=[f"x{i}" for i in range(k*C)]
    scores=[zero]*C
    for i in range(k):
        for j in range(C):
            scores[j]=emit("int.add.checked",scores[j],args[i*C+j])
    index=zero
    best=scores[0]
    for j,score in enumerate(scores[1:],1):
        higher=emit("compare.gt",score,best)
        lower=emit("select",higher,best,score)
        runner=emit("select",emit("compare.gt",lower,runner),lower,runner)
        best=emit("select",higher,score,best)
        index=emit("select",higher,constant(j),index)
    diff=emit("int.sub.checked",best,runner)
    passed=emit("bool.and",emit("compare.ge",best,minimum),emit("compare.ge",diff,gap))
    decision=emit("select",passed,index,reject)
    need(len(ops)==423+C*k,"operation count")
    one=function("reduce",args,ops,scores+[index,best,runner,decision])
    calls=[]
    parameters=[]
    values=[]
    for i in range(batch):
        source=[f"q{i}_{x}" for x in args]
        parameters.extend(source)
        dst=[f"r{i}_{j}" for j in range(RETURN_WIDTH)]
        calls.append(dict(op="call",args=source,out=[typed(d) for d in dst],attrs=dict(function="reduce")))
        values.extend(dst)
    wrapper=function("batch",parameters,calls,values)
    return dict(schema=SCHEMA_V9,module="hcsn_language",exports=["batch"],functions=[one,wrapper])


@lru_cache(maxsize=64)
def build(k,b):
    return verify_program(graph(k,b))


def rows(table):
    need(type(table) is np.ndarray and table.dtype==np.dtype("<i8") and table.shape==(NROWS,C)
         and np.max(table)<=MAX_WEIGHT and np.min(table)>=-MAX_WEIGHT,"frozen matrix")
    return tuple(tuple(row) for row in table.tolist())


def active(keys):
    need(type(keys) in (tuple,list),"addresses")
    a=tuple(keys)
    need(len(a)<=MAX_EVENTS and all(type(x) is int and 0<=x<NROWS for x in a)
         and len(a)==len(set(a)),"invalid event identifiers")
    return a


def gather(frozen,events):
    """No additions or class choices. Each input address contributes all 60 integer values."""
    need(type(events) in (list,tuple) and 1<=len(events)<=MAX_BATCH,"packet size")
    items=[active(a) for a in events]
    k=len(items[0])
    need(all(len(a)==k for a in items),"ragged packet")
    return k,[v for a in items for address in a for v in frozen[address]]


def invoke(frozen,events):
    k,values=gather(frozen,events)
    b=len(events)
    program=build(k,b)
    before=monotonic_ns()
    reply=execute_program(program,"batch",values)
    duration=monotonic_ns()-before
    need(len(reply["values"])==b*RETURN_WIDTH,"return arity")
    result=np.asarray(reply["values"],dtype="<i8").reshape(b,RETURN_WIDTH)
    return result,reply,duration


def identity(k,b):
    p=build(k,b)
    return dict(k=k,b=b,scalar_inputs=k*C*b,scalar_outputs=b*RETURN_WIDTH,
                canonical_bytes=len(p.canonical_bytes),sha256=sha256(p.canonical_bytes).hexdigest())
