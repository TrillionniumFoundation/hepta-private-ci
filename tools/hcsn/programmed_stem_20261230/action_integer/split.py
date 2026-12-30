"""HIA Safe Core specialization at static role selection.
Web rows each fit one kernel. Android uses two disjoint partial sums."""
import argparse
from hashlib import sha256
import json
import random
from make_hia import HERE, SHIFT, canon, check, want
from reader import descriptors

PARTS = tuple("abcdefxy")
PARAMS = ("role", "tag", "flags", "first", "second")
LIMITS = {"x":(100,100), "y":(3,92)}


def contract(part):
    k = min(6, PARTS.index(part))
    spec = descriptors()[k]
    tag = spec["tag"]
    if k == 6:
        tag = int(sha256(bytes.fromhex(spec["digest"])+part.encode()).hexdigest()[:8],16)
        indices = (0,3,4,5,6,1,2) if part=="x" else (7,8,9,11,12,10,13)
        boolean, numbers = indices[:5], indices[5:]
    else:
        boolean, numbers = (*range(15),16,17), (15,)
    limbs = (*numbers, None)[:2]
    weights = tuple(spec["weights"][i] if i is not None else 0 for i in (*boolean,*limbs))
    return k, tag, boolean, limbs, weights


def arguments(info, values):
    k, tag, boolean, limbs, _ = info
    mask = sum(values[i] << j for j,i in enumerate(boolean))
    return [k,tag,mask,*(values[i] if i is not None else 0 for i in limbs)]


def kernel(part, fused):
    k, tag, boolean, _, weights = contract(part)
    ops, memo = [], {}
    def emit(op, *args, value=None):
        t = "bool" if op.startswith(("bool.", "compare.")) else "u32"
        if (op,args,value) in memo:
            return memo[(op,args,value)]
        v = "u"+str(len(ops))
        memo[(op,args,value)] = v
        ops.append(dict(op=op, args=list(args), attrs={} if value is None else {"value":value},
                        out=[dict(name=v,type=t)]))
        return v
    def c(v):
        return emit("const",value=v)
    zero = c(0)
    keep = emit("compare.eq","role",c(k))
    guards = [emit("compare.eq","tag",c(tag)),
              emit("compare.lt","flags",c(1<<len(boolean)))]
    total = c(SHIFT)
    for name,w,cap in zip(PARAMS[-2:], weights[-2:], LIMITS.get(part,(63,0))):
        ok = emit("compare.le",name,c(cap))
        guards.append(ok)
        if w:
            value = emit("select",ok,name,zero)
            if abs(w) != 1:
                value = emit("int.mul.wrap",value,c(abs(w)))
            total = emit("int.add.checked" if w>0 else "int.sub.checked",total,value)
    for j,w in enumerate(weights[:-2]):
        if w:
            test = emit("compare.eq",emit("bit.and","flags",c(1<<j)),zero)
            op = "int.add.checked" if w>0 else "int.sub.checked"
            if fused:
                total = emit("select",test,total,emit(op,total,c(abs(w))))
            else:
                total = emit(op,total,emit("select",test,zero,c(abs(w))))
    for guard in guards:
        keep = emit("bool.and",keep,guard)
    answer = emit("select",keep,total,zero)
    check(len(ops) <= 64, "core length")
    params = [dict(name=name,type="u32") for name in PARAMS]
    block = dict(id="entry",params=params,ops=ops,term=dict(op="ret",values=[answer]))
    fn = dict(name="score",params=params,returns=["u32"],effects=["trap"],entry="entry",blocks=[block])
    return dict(schema="hepta.hia.program.v8",module="act_part_"+part,functions=[fn])


def cases(part):
    info = contract(part)
    k, tag, boolean, limbs, _ = info
    caps = descriptors()[k]["limits"]
    rng = random.Random(0xFB8D37+k)
    panel = [[0]*len(caps),caps]
    panel.extend([[m if j==i else 0 for j,m in enumerate(caps)] for i in range(len(caps))])
    panel.extend([[rng.randrange(m+1) for m in caps] for _ in range(96)])
    out = []
    def add(values, result=0):
        out.append(dict(function="score",arguments=values,expected=dict(status="returned",values=[result])))
    for row in panel:
        sub = [v if i in (*boolean,*limbs) else 0 for i,v in enumerate(row)]
        add(arguments(info,row), want(descriptors()[k],sub))
    init = arguments(info, caps)
    for i in range(7):
        if i != k:
            add([i,*init[1:]])
    for name in PARTS:
        if name != part:
            add([k,contract(name)[1],*init[2:]])
    for idx, val in enumerate([7,tag^1,1<<len(boolean),*(m+1 for m in LIMITS.get(part,(63,0)))]):
        bad = init.copy()
        bad[idx]=val
        add(bad)
        bad=init.copy()
        bad[idx]=0xffffffff
        add(bad)
    add([0xffffffff]*5)
    # Android gets four extra clean random events to match the web workload count.
    if k==6:
        for _ in range(4):
            row = [rng.randrange(m+1) for m in caps]
            sub = [v if i in (*boolean,*limbs) else 0 for i,v in enumerate(row)]
            add(arguments(info,row),want(descriptors()[k],sub))
    check(len(out)==140, "workload length")
    return dict(schema="hepta.hia.agent.workload.v1",cases=out,warmup_iterations=1,repetitions=4)


def produce():
    pending = {}
    tags = set()
    for part in PARTS:
        info = contract(part)
        tags.add(info[1])
        for key, data in (("base",kernel(part,False)),("shared",kernel(part,True)),("workload",cases(part))):
            pending[part+key] = canon(data).decode()
    check(len(tags)==8,"unique tags")
    cost=json.loads((HERE/"cost.json").read_bytes())
    cost["expected_invocations"]="140"
    pending["partcost"]=canon(cost).decode()
    return pending


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--write",action="store_true",help="export generated source and cases under parts/")
    args=p.parse_args()
    obj=produce()
    if args.write:
        folder=HERE/"parts"
        folder.mkdir(exist_ok=True)
        for name,body in obj.items():
            (folder/(name+".json")).write_bytes(body.encode())
    print(json.dumps({k:sha256(v.encode()).hexdigest() for k,v in obj.items()},indent=2))
