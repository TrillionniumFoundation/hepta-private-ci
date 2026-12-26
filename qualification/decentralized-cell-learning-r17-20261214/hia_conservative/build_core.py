"""Comparison-only conservative HIA Core and frozen finite native inputs."""
import hashlib
import json
from pathlib import Path
import random
from predicate import conservative_gate

def parameter(name, typ="u64"):
    return {"name":name,"type":typ}

def operation(code, args, name, typ="u64", **attrs):
    return {"op":code,"args":args,"out":[parameter(name,typ)],"attrs":attrs}

def program():
    names=["m","h","ua_hi","ua_lo","ub_hi","ub_lo"]
    constants=[("m_min",2**16),("m_max",2**28),("h_min",1),
               ("h_max",128),("norm_max",2**31-1),("zero",0)]
    ops=[operation("const",[],name,value=value) for name,value in constants]
    checks=[("compare.ge","m","m_min"),("compare.le","m","m_max"),
            ("compare.ge","h","h_min"),("compare.le","h","h_max"),
            ("compare.eq","ua_hi","zero"),("compare.eq","ub_hi","zero"),
            ("compare.le","ua_lo","norm_max"),("compare.le","ub_lo","norm_max")]
    for i,(code,a,b) in enumerate(checks):
        ops.append(operation(code,[a,b],f"condition_{i}","bool"))
    previous="condition_0"
    for i in range(1,8):
        name=f"conjunction_{i}"
        ops.append(operation("bool.and",[previous,f"condition_{i}"],name,"bool"))
        previous=name
    return {"schema":"hepta.hia.program.v1","module":"r17_two_norm_conservative",
            "exports":["two_norm_conservative"],"functions":[{
                "name":"two_norm_conservative","params":[parameter(n) for n in names],
                "returns":["bool"],"effects":[],"entry":"entry","blocks":[{
                    "id":"entry","params":[parameter(n) for n in names],"ops":ops,
                    "term":{"op":"ret","values":[previous]}}]}]}

def cases():
    chosen=[];seen=set()
    def add(label,args):
        args=tuple(args)
        if args not in seen and len(chosen)<128:
            seen.add(args);chosen.append((label,args))
    base=(2**16,128,0,2**31-1,0,2**31-1)
    add("max_norm_min_gap",base)
    limits=[(0,1,2**16-1,2**16,2**16+1,2**28-1,2**28,2**28+1,2**64-1),
            (0,1,2,127,128,129,2**64-1),(0,1,2**63,2**64-1),
            (0,1,2**31-2,2**31-1,2**31,2**63,2**64-1),
            (0,1,2**63,2**64-1),(0,1,2**31-2,2**31-1,2**31,2**63,2**64-1)]
    for index,values in enumerate(limits):
        for value in values:
            args=list(base);args[index]=value;add(f"boundary_arg{index}",args)
    add("exact_accepts_small_gap",(1,1,0,0,0,0))
    add("exact_accepts_large_single_norm",(2**28,1,0,2**31,0,0))
    rng=random.Random(17020)
    while len(chosen)<128:
        if len(chosen)%2:
            add("seeded_full_u64",[rng.getrandbits(64) for _ in range(6)])
        else:
            add("seeded_admitted",(rng.randrange(2**16,2**28+1),rng.randrange(1,129),
                                  0,rng.randrange(2**31),0,rng.randrange(2**31)))
    return chosen

def evaluate_graph(core,args):
    block=core["functions"][0]["blocks"][0]
    values={p["name"]:value for p,value in zip(block["params"],args)}
    for ins in block["ops"]:
        a=[values[n] for n in ins["args"]]
        code=ins["op"]
        if code=="const": v=ins["attrs"]["value"]
        elif code=="compare.ge": v=a[0]>=a[1]
        elif code=="compare.le": v=a[0]<=a[1]
        elif code=="compare.eq": v=a[0]==a[1]
        elif code=="bool.and": v=a[0] and a[1]
        else: raise ValueError("unexpected opcode")
        values[ins["out"][0]["name"]]=v
    return values[block["term"]["values"][0]]

def main():
    root=Path(__file__).resolve().parent
    frozen=json.loads((root/"NATIVE_SOURCE_FROZEN.json").read_text())
    for name,expected in frozen["sources"].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("source changed: "+name)
    core=program(); chosen=cases(); accepted=0
    for label,args in chosen:
        expected=conservative_gate(*args)
        if evaluate_graph(core,args)!=expected: raise ValueError("graph mismatch: "+label)
        if expected:
            m,h,ahi,alo,bhi,blo=args
            ua=2**64*ahi+alo;ub=2**64*bhi+blo
            if not 2*h*(ua+ub)<256*m*m: raise ValueError("unsound acceptance")
            accepted+=1
    workload={"schema":"hepta.hia.agent.workload.v1",
              "cases":[{"function":"two_norm_conservative","arguments":list(args),
                        "expected":{"status":"returned","values":[conservative_gate(*args)]}}
                       for _,args in chosen],"warmup_iterations":0,"repetitions":1}
    objective={"schema":"hepta.hia.agent.objective.v1","metric":"artifact_bytes",
               "required_claims":["core_admission","encoding_check","lowering_refinement"],
               "allow_unchanged":True,"min_improvement_ratio":0.0}
    costs={"schema":"hepta.hia.agent.cost-policy.v1","expected_invocations":"0",
           "external_costs":{"discovery_wall_ns":None,"model_tokens":None,"model_wall_ns":None},
           "external_costs_complete":False}
    folder=root/"native_results";folder.mkdir(exist_ok=True)
    generated={"two_norm_conservative.hia.json":core,"native_results/workload.json":workload,
               "native_results/objective.json":objective,"native_results/cost_policy.json":costs,
               "native_results/case_labels.json":[label for label,_ in chosen]}
    hashes={}
    for name,obj in generated.items():
        data=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()
        (root/name).open("xb").write(data);hashes[name]=hashlib.sha256(data).hexdigest()
    result={"schema":"hepta.r17.hia-conservative.build.v1","functions":1,"blocks":1,
            "operations":len(core["functions"][0]["blocks"][0]["ops"]),"effects":[],
            "local_cases":len(chosen),"local_accepted":accepted,"local_refused":len(chosen)-accepted,
            "graph_disagreements":0,"unsound_acceptances":0,"native_execution":False,
            "artifact_sha256":hashes}
    (folder/"construction.json").open("x").write(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True))

if __name__=="__main__":
    main()

