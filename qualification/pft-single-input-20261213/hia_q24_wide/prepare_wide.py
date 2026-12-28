"""Prepare bounded Q24 HIA source and fixed cases; never load native code."""
from pathlib import Path
import gzip,hashlib,itertools,json,random
ROOT=Path(__file__).resolve().parent
Q=1<<24
A=1<<62
B=8*Q
SEED=60912402
def dump(name,value):
    (ROOT/name).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")
def typed(name,typ="i64"): return {"name":name,"type":typ}
def op(name,opcode,*args,typ="i64",attrs=None):
    return {"op":opcode,"args":list(args),"attrs":attrs or {},"out":[typed(name,typ)]}
def const(name,value): return op(name,"const",attrs={"value":value})
def expected(l,r,b):
    n=l+r+b*Q
    return (1 if n>=0 else -1)*(abs(n)//Q)
def main():
    params=[typed("left"),typed("right"),typed("bias")]
    guards=[const("min_partial",-A),const("max_partial",A),const("min_bias",-B),const("max_bias",B)]
    for name,lo,hi in [("left","min_partial","max_partial"),("right","min_partial","max_partial"),("bias","min_bias","max_bias")]:
        guards += [op(name+"_low","compare.ge",name,lo,typ="bool"),
                   op(name+"_high","compare.le",name,hi,typ="bool"),
                   op(name+"_ok","bool.and",name+"_low",name+"_high",typ="bool")]
    guards += [op("partials_ok","bool.and","left_ok","right_ok",typ="bool"),
               op("valid","bool.and","partials_ok","bias_ok",typ="bool")]
    operations=[
        const("scale",Q),const("zero",0),const("one",1),const("minus_one",-1),
        op("ql","int.div.checked","l","scale"),op("rl","int.rem.checked","l","scale"),
        op("qr","int.div.checked","r","scale"),op("rr","int.rem.checked","r","scale"),
        op("remainder_sum","int.add.checked","rl","rr"),
        op("carry","int.div.checked","remainder_sum","scale"),
        op("remainder","int.rem.checked","remainder_sum","scale"),
        op("quotient_sum","int.add.checked","ql","qr"),
        op("quotient_with_carry","int.add.checked","quotient_sum","carry"),
        op("t","int.add.checked","quotient_with_carry","b"),
        op("t_positive","compare.gt","t","zero",typ="bool"),
        op("t_negative","compare.lt","t","zero",typ="bool"),
        op("remainder_positive","compare.gt","remainder","zero",typ="bool"),
        op("remainder_negative","compare.lt","remainder","zero",typ="bool"),
        op("must_decrement","bool.and","t_positive","remainder_negative",typ="bool"),
        op("must_increment","bool.and","t_negative","remainder_positive",typ="bool"),
        op("increment_or_zero","select","must_increment","one","zero"),
        op("correction","select","must_decrement","minus_one","increment_or_zero"),
        op("score","int.add.checked","t","correction")]
    core={"schema":"hepta.hia.program.v1","module":"pft_q24_bounded_wide",
      "exports":["finalize_bounded_wide"],"functions":[{
      "name":"finalize_bounded_wide","params":params,"returns":["i64"],"effects":["trap"],"entry":"entry",
      "blocks":[
        {"id":"entry","params":params,"ops":guards,"term":{"op":"branch","cond":"valid",
         "then":{"target":"compute","args":["left","right","bias"]},"else":{"target":"reject","args":[]}}},
        {"id":"compute","params":[typed("l"),typed("r"),typed("b")],"ops":operations,
         "term":{"op":"ret","values":["score"]}},
        {"id":"reject","params":[],"ops":[],"term":{"op":"trap","code":"bounds"}}]}]}
    dump("core.json",core)
    original=ROOT.parent/"hia_q24"/"workload.json"
    original_bytes=original.read_bytes()
    rows=[]
    for i,case in enumerate(json.loads(original_bytes)["cases"][:300]):
        l,r,b=map(int,case["arguments"])
        assert abs(l)<=A and abs(r)<=A and abs(b)<=B
        val=expected(l,r,b)
        assert case["expected"]["values"]==[val]
        rows.append({"group":"original_collected_q24","group_index":i,
                     "arguments":list(map(str,(l,r,b))),"expected":str(val)})
    edges=[-A,-A+1,-A+Q-1,-Q-1,-Q,-Q+1,-1,0,1,Q-1,Q,Q+1,A-Q+1,A-1,A]
    biases=[-B,-B+1,-2,-1,0,1,2,B-1,B]
    for i,(l,r,b) in enumerate(itertools.product(edges,edges,biases)):
        rows.append({"group":"boundary_grid","group_index":i,
                     "arguments":list(map(str,(l,r,b))),"expected":str(expected(l,r,b))})
    rng=random.Random(SEED)
    for i in range(512):
        l,r,b=rng.randint(-A,A),rng.randint(-A,A),rng.randint(-B,B)
        rows.append({"group":"seeded_bounded","group_index":i,
                     "arguments":list(map(str,(l,r,b))),"expected":str(expected(l,r,b))})
    assert len(rows)==2837
    payload=(json.dumps(rows,sort_keys=True,separators=(",",":"))+"\n").encode()
    (ROOT/"positive_cases.json.gz").write_bytes(gzip.compress(payload,mtime=0))
    traps=[]
    for index in range(3):
        bound=A if index<2 else B
        for value in (bound+1,-bound-1,(1<<63)-1,-(1<<63)):
            args=[0,0,0];args[index]=value
            traps.append({"arguments":list(map(str,args)),"expected_signal":"SIGABRT","core_trap":"bounds"})
    dump("trap_cases.json",traps)
    small=[(0,0,0),(A,A,B),(-A,-A,-B),(A,A,-B),(-A,-A,B),
           (Q-1,Q-1,0),(-Q+1,-Q+1,0),(Q-1,0,-1),(-Q+1,0,1),
           (A,-A,1),(A-1,-A,-1),(-A+1,A,1)]
    dump("workload.json",{"schema":"hepta.hia.agent.workload.v1","repetitions":1,
         "warmup_iterations":0,"cases":[{"function":"finalize_bounded_wide",
         "arguments":[l,r,b],"expected":{"status":"returned","values":[expected(l,r,b)]}}
         for l,r,b in small]})
    dump("objective.json",{"schema":"hepta.hia.agent.objective.v1","metric":"artifact_bytes",
         "allow_unchanged":True,"min_improvement_ratio":0.0,
         "required_claims":["core_admission","encoding_check"]})
    dump("cost_policy.json",{"schema":"hepta.hia.agent.cost-policy.v1","expected_invocations":"0",
         "external_costs_complete":False,"external_costs":{"discovery_wall_ns":None,"model_tokens":None,"model_wall_ns":None}})
    files={}
    for name in ["prepare_wide.py","verify_wide.py","PROTOCOL.zh-CN.md","core.json",
                 "positive_cases.json.gz","trap_cases.json","workload.json","objective.json","cost_policy.json"]:
        data=(ROOT/name).read_bytes()
        files[name]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    manifest={"schema":"pft-q24-wide-freeze-v1","files":files,"positive_cases":len(rows),
      "out_of_domain_cases":len(traps),"seed":SEED,
      "original_workload_sha256":hashlib.sha256(original_bytes).hexdigest(),
      "original_collected_rows":300,"domain":{"partial_abs_max":str(A),"bias_abs_max":str(B),"q24_scale":str(Q)},
      "native_executed":False,"scope":"Exact bounded scalar aggregation; no new dot products or model training"}
    dump("freeze.json",manifest)
    print(json.dumps(manifest,sort_keys=True))
if __name__=="__main__": main()

